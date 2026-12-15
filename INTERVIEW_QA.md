# Interview Q&A

Ten questions a consulting partner is likely to ask, answered from this repo's actual results ([RESULTS.md](RESULTS.md)). All money is in USD. Where an answer does simple arithmetic on two reported numbers, the working is shown.

---

### 1. "Give me the answer in one sentence."
Offer retention to the 869 customers (8.6% of the base) whose expected saved value beats the $25 offer cost. That costs $21.7K and is expected to return $20.2K net (93% ROI), whereas offering it to everyone loses $174.6K.

Follow-up I would add: the plan breaks even at a 10.4% save rate, and on actual churn outcomes the same list nets $12.2K, so I would call the range $12K to $20K and prove the save rate with a pilot before scaling.

---

### 2. "Your best model had an AUC of 0.99. Why didn't you use it?"
Because I don't believe it. With the 12-month transaction features, XGBoost gets a test AUC of 0.993 and a top-decile lift of 6.14x, almost the maximum possible (6.2x). The data is a single snapshot: for someone who already closed the card, "last 12 months of spend" includes the months they were leaving, so the feature is partly the outcome. Without those four features the model gets 0.862, which is what I would expect a deployable churn model to look like.

In production I would bring transaction trends back, but measured over a window that ends **before** the prediction window. This dataset has no dates, so I couldn't build that. Even the deployable model has some leftover risk: all 54 customers with 6 contacts in a year churned, and some of those calls were probably the cancellation.

---

### 3. "The save rate is made up. How much does your answer depend on it?"
A lot, and I say so. The value-based list breaks even at a **10.4%** save rate, against 20% assumed. At 10% it loses $739; at 30% it makes $41.2K. In the stress grid (save rate 10/20/30% × offer cost 1x/1.5x × margin base/−20%) the list makes money in 7 of 12 scenarios. Every losing scenario has either a 10% save rate, or a 20% save rate with both a 50% cost overrun *and* 20% lower margins.

So the key question for the client is: "Do we believe this offer keeps at least 1 in 10 would-be churners?" A blanket offer would need 64.4%, which nobody would believe.

---

### 4. "Why not just target the customers most likely to churn? That's what the model is for."
Because the riskiest customers are often not worth saving. The top 10% by churn probability (1,013 customers) churn at 68.8%, but they hold only 25.8% of value at risk, and targeting them **loses $5,048**. Many are low-spend accounts. At a 20% save rate, a customer worth $50 returns at most $10 against a $25 offer.

Ranking by expected gain flips this to a $20,247 profit. Only 276 of the 869 value-based customers are in the top 10% by risk. The 3×3 grid shows why: the high-risk, high-CLV cell has 861 customers (8.5% of the base) but 48.4% of all value at risk.

---

### 5. "You're multiplying probabilities by dollars. Are the probabilities right?"
I checked. The reliability curve on the test set sits close to the diagonal, and the out-of-fold mean predicted churn is 16.03% against an actual rate of 16.07%. I avoided class reweighting and SMOTE precisely because they distort probabilities. Isotonic calibration improved the cross-validated Brier score only slightly (0.0899 → 0.0896) and was marginally worse on the test set (0.0906 → 0.0909): the raw XGBoost was already well calibrated.

Overall calibration is not the same as calibration at the top of the list, though. For the 869 customers I target, predicted churn averages 42.2% and actual churn is 37.7%. That gap is why I show the actual-outcome check ($12.2K net instead of $20.2K).

---

### 6. "$20K net return is tiny. Why should a bank care?"
The dataset is 10,127 customers, so the dollar totals are small. What carries over is the per-customer economics: about $23 of expected net return per targeted customer ($20,247 ÷ 869), against a blanket campaign that destroys about $17 per customer ($174,584 ÷ 10,127). For an issuer with millions of cards, the same targeting rule scales with the book, provided the save rate holds.

The bigger point for a client is the **avoided loss**: the default instinct of "send everyone an offer" or "send the riskiest an offer" loses money here, and this analysis shows it before the budget is spent.

---

### 7. "Where do your CLV numbers come from?"
They are assumptions, not data, and are labelled as such everywhere. Annual margin = 2% interchange × 12-month spend + 10% net interest margin × revolving balance − $50 servicing cost, discounted over 3 years at 10% (annuity factor 2.487). That gives a mean CLV of $384 and a median of $381; 848 customers have a negative CLV.

All values were fixed in `config/assumptions.yaml` before I saw any results, each with a one-line rationale. If revenue rates are 20% lower, the same list still makes $10.0K. Anyone can change them on the Assumptions sheet of the Excel model and watch the ROI update.

---

### 8. "Some of the customers you target would have stayed anyway. Aren't you paying them for nothing?"
Yes, and the model already prices that in: the $25 is charged to every targeted customer, but only the expected would-be churners (p) times the save rate count as value saved. What the model cannot do is tell me *who responds* to the offer. That needs uplift modelling, which needs data from a past campaign with a control group, and this dataset has none.

That is the second reason for the holdout pilot: it gives the bank the treatment-vs-control data to build an uplift model in round two.

---

### 9. "How would you prove this works?"
A randomised holdout. Build the value-based list, randomly split it into treatment (gets the offer) and control (gets nothing), wait 90 days, and measure the save rate as 1 − treated churn ÷ control churn. Then re-run the business case with the *measured* save rate.

I sized it in advance: with the list's expected churn of 42.2%, detecting a 20% save rate needs **516 customers per arm** (5% significance, 80% power). Confirming a save rate near break-even (10%) needs **2,116 per arm**. One month's list here is only 869, so the pilot would need to pool several monthly waves, or run on the bank's full book. The control group is the cost of knowing, so I would keep it as small as the power calculation allows.

---

### 10. "What's the weakest part of this, and what would you do with more time?"
The weakest part is the data itself: a snapshot with no dates, so I cannot fully separate warning signs from churn already in progress, and there is no campaign history to measure a save rate or uplift. In order, with more time and data, I would:
1. Get monthly history to build features from a window *before* the churn window, and re-test the transaction features properly.
2. Run the holdout pilot to replace the assumed 20% save rate with a measured one.
3. Use the pilot's treatment and control groups to build an uplift model: target customers the offer *changes*, not just customers likely to leave.
4. Replace assumed economics with the issuer's actual interchange, funding cost, credit losses and rewards cost.
5. Test different offers (a fee waiver vs a statement credit) at different prices, since offer cost is the second-biggest lever after save rate.
