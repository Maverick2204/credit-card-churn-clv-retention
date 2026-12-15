# Decisions

Every choice in this project, in plain English: **what I chose**, **the alternative**, and **why**. Numbers are from [RESULTS.md](RESULTS.md).

---

## Data

### 1. Drop the two `Naive_Bayes_Classifier_*` columns before anything else
- **Chose:** delete them inside `load_data()`, so no later step can see them. A test checks this.
- **Alternative:** keep them as features.
- **Why:** they are the outputs of someone else's churn model, built using the answer. Using them is leakage: the model would look brilliant on this file and be useless in production, where those columns do not exist.

### 2. Never use `CLIENTNUM` as a feature; also drop `Avg_Open_To_Buy`
- **Chose:** exclude the ID (a test checks this) and `Avg_Open_To_Buy`.
- **Alternative:** feed every column in.
- **Why:** an ID is a label, not behaviour; any pattern it shows is an accident of how IDs were assigned. `Avg_Open_To_Buy` equals `Credit_Limit − Total_Revolving_Bal` on every row, so it adds no information and only makes the logistic regression coefficients unstable.

### 3. Keep "Unknown" as its own category
- **Chose:** treat "Unknown" in education, marital status and income (749 to 1,519 rows each) as a real level.
- **Alternative:** impute the most common value, or drop the rows.
- **Why:** dropping would lose up to 15% of customers; imputing invents data. "Did not tell the bank" can itself be a signal, and one-hot encoding handles it at no cost.

### 4. Keep amounts in USD
- **Chose:** report everything in USD, as in the dataset, and label it.
- **Alternative:** convert to INR for an Indian audience.
- **Why:** any exchange rate would be an extra assumption that changes nothing about the decision, and the interchange and interest-margin assumptions are US card economics.

---

## Leakage

### 5. Treat the four transaction features as possibly leaky and test both ways
- **Chose:** define "behaviour features" as `Total_Trans_Amt`, `Total_Trans_Ct`, `Total_Amt_Chng_Q4_Q1`, `Total_Ct_Chng_Q4_Q1`; train every model with and without them.
- **Alternative:** use all features, as most public notebooks on this dataset do.
- **Why:** the file is one snapshot. For a customer who has already closed the card, "last 12 months of transactions" includes the months when they were winding down, so a fall in spend is partly the churn itself, not a warning of it. The evidence: with these features XGBoost reaches a test AUC of 0.993 and a top-decile lift of 6.14x, close to the maximum possible 6.2x. Real churn models are rarely that good, which suggests the features are describing the outcome.

### 6. Use the model WITHOUT behaviour features for the business case
- **Chose:** `without_behaviour` (test AUC 0.862) as the deployable model.
- **Alternative:** `with_behaviour` (test AUC 0.993).
- **Why:** a bank wants to act *before* a customer has already stopped using the card; by the time spend has collapsed, the offer is probably too late. The without-behaviour model is the honest, conservative estimate. A bank *could* use transaction trends in production, but only if they are measured over a window that ends **before** the period in which churn is predicted (for example, features from months −12 to 0, churn in months 1 to 3). This dataset has no dates, so that cannot be built here. The switch is one line in `config/assumptions.yaml` (`business_case_feature_set`).
- **Remaining risk I am open about:** `Contacts_Count_12_mon` and `Total_Revolving_Bal` may also partly reflect churn in progress. All 54 customers with 6 contacts churned, which suggests some of those calls *were* the cancellation, and 36% of customers with a zero revolving balance churned, which may include people who paid off the card to close it. I kept them because a bank does see contacts and balances before closure. That is a judgement call, and a reviewer could reasonably disagree.

---

## Modelling

### 7. Stratified 80/20 split, 5-fold CV on the 80%, seed 42 everywhere
- **Chose:** all tuning and model choices use cross-validation on the training 80%; the 20% test set is used only to report results.
- **Alternative:** tune on the test set, or use a single split.
- **Why:** if you choose models on the test set, the test score stops being an honest estimate. Stratifying keeps the 16% churn rate the same in every split. One fixed seed makes every number reproduce exactly. I checked this: deleting all outputs and rerunning gives identical results.

### 8. Logistic regression baseline, XGBoost challenger, light tuning only
- **Chose:** a 6-combination grid (depth 3/4/5 × learning rate 0.05/0.1, 300 trees). The best was depth 3, learning rate 0.05.
- **Alternative:** a large random search, or more model types.
- **Why:** the brief asked for light tuning, and the gap between the models (CV AUC 0.785 vs 0.877) is far bigger than anything tuning would add. Honest caveat: the winner sits at the edge of the grid (the shallowest and slowest setting), so a wider grid *might* find slightly better settings. I did not chase it.

### 9. No class weights or oversampling (SMOTE)
- **Chose:** train on the natural 16% churn rate.
- **Alternative:** `scale_pos_weight` or SMOTE to "balance" the classes.
- **Why:** this model's probabilities are multiplied by dollars. Reweighting inflates predicted probabilities, so every expected-value number would be too high and would need re-calibrating. A 16% churn rate is imbalanced but not extreme, and the unweighted model already ranks well (top-decile lift 4.39x). I did not test a reweighted version.

### 10. Report AUC, PR-AUC, top-decile lift and a gains table, not accuracy
- **Why:** with 16% churners, a model that says "nobody churns" is 84% accurate and useless. AUC measures ranking. PR-AUC shows how clean the top of the list is. Lift and gains answer the business question: the top 10% of scores contains 4.39x the average churn rate and 44% of all churners (test set, `outputs/tables/gains_test_xgboost.csv`).

### 11. Calibration: checked, and isotonic calibration applied, but it was nearly unnecessary
- **Chose:** compare raw vs isotonic-calibrated XGBoost on *cross-validated training* Brier score and keep whichever is lower. Calibrated won narrowly (0.0896 vs 0.0899).
- **Alternative:** skip calibration, or decide on the test set.
- **Why:** we multiply probabilities by money, so a predicted 40% must mean about 40%. Honest result: XGBoost without class weights was already well calibrated (see `outputs/figures/reliability_curve.png`). On the test set calibration made Brier slightly *worse* (0.0906 → 0.0909). The decision rule was fixed in advance, so I kept it rather than switch after seeing the test score. Either way, the out-of-fold mean score (16.03%) matches the actual churn rate (16.07%).

### 12. SHAP from XGBoost's built-in TreeSHAP, on the uncalibrated model
- **Chose:** `booster.predict(..., pred_contribs=True)`, then sum the one-hot columns back to their original feature.
- **Alternative:** `shap.TreeExplainer`.
- **Why:** `shap.TreeExplainer` cannot read XGBoost 3.x models (a version bug). XGBoost's built-in function is the same TreeSHAP algorithm. Calibration is a monotone re-mapping, so it does not change which features drive the ranking. Top drivers: revolving balance, months inactive, contacts with the bank, number of products held.

### 13. Score every customer out-of-fold for the business case
- **Chose:** 5-fold `cross_val_predict` over all 10,127 customers, so each customer's score comes from a model that never saw them.
- **Alternative:** run the business case on the 2,026 test customers only, or score customers with a model trained on them.
- **Why:** a business case on 20% of the book would need scaling up; scoring customers with a model trained on them would overstate their risk accuracy. Out-of-fold scores give an honest probability for everyone (AUC 0.878, Brier 0.089). Small caveat: the hyperparameters were chosen on the 80% training split, which overlaps these folds; with 6 combinations the optimism is negligible.

---

## CLV

### 14. CLV = value *if the customer stays*, without churn inside it
- **Chose:** CLV = (interchange × spend + net interest margin × revolving balance − servicing cost) × 3-year annuity factor at 10% (2.487).
- **Alternative:** a survival-weighted CLV that already discounts for churn.
- **Why:** churn probability is applied once, explicitly, in value at risk and in expected gain. Putting it inside CLV as well would count churn twice. Margin is held flat (no growth) and cash flows are discounted at the end of each year, the simplest defensible choice.

### 15. Assumption values fixed before any results were seen
- **Chose:** wrote `config/assumptions.yaml` (2% interchange, 10% net interest margin, $50 servicing, 10% discount rate, 3 years, 20% save rate, $25 offer, $10K budget) before running any model.
- **Alternative:** tune assumptions until the answer looks good.
- **Why:** assumptions chosen after seeing results are a way of choosing the answer. Instead, the stress test and the live Excel model show how the answer moves when they change.

### 16. Accept that churners' CLV is computed from their already-falling spend
- **What happens:** churners' mean CLV is $197 vs $420 for stayers.
- **Why I left it:** a bank scoring live customers would also use observed spend, so this mirrors production. But it is part of why value saved on *actual* labels comes out lower than the model-based figure (decision 21).

---

## Segmentation and targeting

### 17. Tertiles (equal thirds) for the 3×3 grid
- **Chose:** `qcut` into three equal-count groups on churn probability and on CLV.
- **Alternative:** fixed thresholds (for example, churn above 50% = high).
- **Why:** tertiles are what was asked for, need no arbitrary cut-offs and give every row and column the same size. One effect: churn is concentrated, so "high risk" spans a wide range, from a 13% to a 100% predicted churn probability, while "low risk" is everything below 3%.

### 18. Expected net gain = p × save rate × CLV − offer cost; target while gain > 0
- **Chose:** the offer cost is paid for **every** targeted customer, including those who would have stayed anyway.
- **Alternative:** charge the cost only to customers who accept or are saved.
- **Why:** a statement credit or fee waiver goes to everyone you send it to. Charging only the saved customers would understate cost. "Gain > 0" is the economist's rule: keep spending while the next dollar returns more than a dollar.

### 19. Value-based targeting instead of "target the riskiest"
- **Result:** top 10% by risk loses $5,048; value-based targeting makes $20,247. Only 276 of the 869 value-based customers are in the top 10% by risk.
- **Why:** the riskiest customers include many low-spend accounts. Saving a customer worth $50 with a $25 offer at a 20% save rate never pays. The value-based list has a lower average churn probability (42%) but a much higher average CLV ($643).

### 20. Budget-constrained version: rank by expected gain and fund from the top
- **Chose:** with $10,000 at $25 per offer, fund the 400 customers with the highest expected gain (only if gain > 0).
- **Why:** this is the greedy, optimal choice when every offer costs the same. ROI rises to 167% because only the best part of the list is funded, but total net return is lower ($16,668 vs $20,247). If the budget is fixed, this is the answer; if it can flex, fund all 869.

### 21. Report value saved two ways: model probabilities, and actual churn labels
- **Chose:** the headline uses model probabilities (what the bank knows when it decides); a check column uses real outcomes.
- **Result:** on actual labels the value-based list nets $12,213, not $20,247. The list's actual churn rate is 37.7% vs 42.2% predicted.
- **Why it is lower:** (a) choosing customers with the highest *predicted* gain also picks some whose risk the model overstates (the winner's curse); (b) actual churners have lower CLV (decision 16). I report it because a partner will trust the headline more if the downside is already on the table. The plan still makes money on actual outcomes.

---

## Stress test

### 22. Keep the target list fixed, then re-value it under each scenario
- **Chose:** choose the list at base assumptions, then ask what it earns if reality is worse.
- **Alternative:** re-optimise the list under each scenario (also reported, in `outputs/tables/stress_test.csv`).
- **Why:** the bank commits to a list before it knows the true save rate, so the fixed list is the real risk. Re-optimising is always positive (it simply targets fewer people), so it hides the risk. Result: the fixed list makes money in 7 of 12 scenarios and loses up to $16,710 in the worst one (10% save rate, cost ×1.5, margin −20%).

### 23. "Margin −20%" cuts the revenue rates, not the net margin
- **Chose:** multiply interchange and net interest margin by 0.8; servicing cost unchanged.
- **Alternative:** multiply annual net margin by 0.8.
- **Why:** for a customer with a negative margin, multiplying the net margin by 0.8 would make them look *better*. Cutting revenue is what a fall in interchange rates or interest income actually means.

### 24. Break-even save rate as a closed formula
- **Formula:** save rate* = (customers × offer cost) ÷ Σ(p × CLV) over the list.
- **Result:** 10.4% for the value-based list (15.5% if offers cost 50% more; 12.8% on actual labels); blanket needs 64.4%.
- **Why:** it reduces the biggest unknown to one number a CXO can judge: "do we believe this offer keeps at least 1 in 10 would-be churners?"

---

## Deliverables

### 25. Excel: named input cells and live formulas, with model scores pasted as data
- **Chose:** each assumption is a named cell (`save_rate`, `offer_cost`, ...); the Customers sheet computes margin, CLV, gain and target flags with formulas; Strategies and Stress use `SUMPRODUCT`. The top-10% and budget lists use a `LARGE()` cut-off, so they re-select when inputs change.
- **Why:** the brief asked that someone can change the save rate and watch the ROI move. Churn probabilities are model output and do not depend on the business assumptions, so they are data. I checked every Excel result against Python (all 5 strategies and all 12 stress scenarios match exactly) and confirmed that setting the save rate to 10% re-selects 294 customers with a $3,562 net return, matching the Python re-optimised scenario.

### 26. Deck and RESULTS.md generated from `outputs/results.json`
- **Chose:** python-pptx and a report script read the same JSON the pipeline writes.
- **Alternative:** type numbers into slides and markdown by hand.
- **Why:** typed numbers drift from the code. This also caught a real bug: the break-even was stored rounded (0.1035) and re-rounded to "10.3%", when the true value 10.352% is 10.4%. Values are now stored unrounded.

### 27. Holdout test sized before it is proposed
- **Chose:** a two-proportion sample-size calculation (5% significance, 80% power) in `src/holdout.py`.
- **Result:** 516 customers per arm to detect a 20% save rate; 2,116 per arm to confirm a save rate near break-even (10%).
- **Why:** one month's list here is only 869 customers, so a single-wave test on this book cannot prove the save rate. Saying "run an A/B test" without checking whether it can detect anything is a common mistake.

### 28. Commit the raw data
- **Why:** the dataset is CC0 (public domain) and 1.5 MB, so anyone can clone the repo and run one command. No Kaggle account is needed.
