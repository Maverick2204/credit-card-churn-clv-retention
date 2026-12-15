# Results

Every number below is written by `src/report.py` from `outputs/results.json`, which the pipeline (`python -m src.run_all`) produces. Nothing is typed by hand. Money is in **USD**. CLV and the business case rest on **assumptions** in `config/assumptions.yaml`, not on data.

## Data
- Customers: **10,127**; churners: 1,627; churn rate: **16.07%**
- Missing cells: 0; duplicate rows: 0; duplicate IDs: 0
- Naive_Bayes columns dropped: 2
- 'Unknown' values: Education_Level 1,519, Marital_Status 749, Income_Category 1,112

## Model performance: leakage check (20% test set; CV = 5-fold on the 80% training set)

| Feature set | Model | Features | CV AUC | Test AUC | Test PR-AUC | Top-decile lift |
|---|---|---|---|---|---|---|
| with_behaviour | logistic_regression | 18 | 0.9242 | 0.9167 | 0.7370 | 4.94x |
| with_behaviour | xgboost | 18 | 0.9935 | 0.9931 | 0.9676 | 6.14x |
| without_behaviour | logistic_regression | 14 | 0.7850 | 0.7536 | 0.4800 | 3.56x |
| without_behaviour | xgboost | 14 | 0.8770 | 0.8619 | 0.6306 | 4.39x |

## Business-case model: XGBoost, `without_behaviour` (14 features)
- Tuned parameters (5-fold CV on train): {'learning_rate': 0.05, 'max_depth': 3}
- Champion by CV AUC: **xgboost** ({'logistic_regression': 0.785, 'xgboost': 0.877})

| Test-set model | AUC | PR-AUC | Top-decile lift | Brier |
|---|---|---|---|---|
| logistic_regression | 0.7536 | 0.4800 | 3.56x | 0.1109 |
| xgboost | 0.8619 | 0.6306 | 4.39x | 0.0906 |
| xgboost_calibrated | 0.8622 | 0.6321 | 4.33x | 0.0909 |
- Calibration: CV Brier raw 0.0899 vs isotonic 0.0896; calibrated model used: **True**
- Out-of-fold scores, all 10,127 customers (used in the business case): AUC 0.8777, PR-AUC 0.6380, top-decile lift **4.28x**, Brier 0.0889, mean score 16.03% (actual churn 16.07%)
- Top 5 SHAP drivers: Total_Revolving_Bal, Months_Inactive_12_mon, Contacts_Count_12_mon, Total_Relationship_Count, Credit_Limit

## CLV (3-year, discounted, USD; assumption-driven)
- Mean annual margin $154; CLV mean **$384**, median $381, 10th-90th percentile $13 to $709
- Customers with negative CLV: 848; CLV of whole book $3,887,535

## Value at risk (churn probability x CLV, USD)
- Total: **$392,956**
- Top 10% by churn probability (1,013 customers): **$101,384** = 25.8% of total (actual churn 68.8%)
- High-risk x high-CLV cell (861 customers): $190,332 = **48.4%** of total

## Strategy comparison (save rate 20%, offer cost $25, budget $10,000)

| Strategy | Targeted | Cost | Value saved | Net return | ROI | Value saved on actual churn labels | Net return on actual labels |
|---|---|---|---|---|---|---|---|
| No campaign | 0 | $0 | $0 | **$0** | n/a | $0 | $0 |
| Blanket (everyone) | 10,127 | $253,175 | $78,591 | **-$174,584** | -69.0% | $64,076 | -$189,099 |
| Top 10% by churn probability | 1,013 | $25,325 | $20,277 | **-$5,048** | -19.9% | $15,444 | -$9,881 |
| Value-based (gain > 0) | 869 | $21,725 | $41,972 | **$20,247** | 93.2% | $33,938 | $12,213 |
| Value-based, budget $10,000 | 400 | $10,000 | $26,668 | **$16,668** | 166.7% | $20,713 | $10,713 |

Value saved uses model probabilities (what the bank knows when it decides). The last two columns re-compute it with real churn outcomes as a check. They are lower for every strategy: customers who actually churned have lower CLV than the model's probabilities imply (their spend was already falling), and ranking by predicted gain also picks some customers whose risk the model over-states. Treat the model-based figures as optimistic.

## Stress test (value-based list fixed at base assumptions, then re-valued)

| Save rate | Offer cost | Margin multiplier | Net return (fixed list) | ROI (fixed list) | Targeted if re-optimised | Net return if re-optimised |
|---|---|---|---|---|---|---|
| 10% | $25.00 | 1.0 | -$739 | -3.4% | 294 | $3,562 |
| 10% | $25.00 | 0.8 | -$5,848 | -26.9% | 158 | $1,403 |
| 10% | $37.50 | 1.0 | -$11,602 | -35.6% | 105 | $1,183 |
| 10% | $37.50 | 0.8 | -$16,710 | -51.3% | 36 | $372 |
| 20% | $25.00 | 1.0 | $20,247 | 93.2% | 869 | $20,247 |
| 20% | $25.00 | 0.8 | $10,030 | 46.2% | 605 | $10,922 |
| 20% | $37.50 | 1.0 | $9,384 | 28.8% | 496 | $11,880 |
| 20% | $37.50 | 0.8 | -$833 | -2.6% | 295 | $5,599 |
| 30% | $25.00 | 1.0 | $41,232 | 189.8% | 1,276 | $43,458 |
| 30% | $25.00 | 0.8 | $25,907 | 119.2% | 959 | $26,062 |
| 30% | $37.50 | 1.0 | $30,370 | 93.2% | 869 | $30,370 |
| 30% | $37.50 | 0.8 | $15,045 | 46.2% | 605 | $16,384 |

- Fixed list positive in 7 of 12 scenarios
- **Break-even save rate**, value-based list: **10.4%** (15.5% at 1.5x offer cost; 12.8% using actual churn labels); blanket: 64.4%

## Holdout test sizing (two-proportion test, 5% significance, 80% power)

| True save rate | Control churn | Treated churn | Customers per arm |
|---|---|---|---|
| 10% | 42.2% | 38.0% | 2,116 |
| 20% | 42.2% | 33.7% | 516 |
| 30% | 42.2% | 29.5% | 222 |
