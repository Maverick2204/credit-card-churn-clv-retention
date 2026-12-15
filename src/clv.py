"""Step 4: customer lifetime value (USD) from the assumptions in config/assumptions.yaml. Assumptions, not data."""
import pandas as pd

from src.common import ID_COL, OUT, TARGET, load_config, load_data, save_results


def annuity_factor(rate, years):
    """Present value of 1 USD received at the end of each year for `years` years."""
    return sum(1 / (1 + rate) ** t for t in range(1, years + 1))


def annual_margin(trans_amt, revolving_bal, c, margin_mult=1.0):
    """interchange x spend + net interest margin x revolving balance - servicing cost (USD per year).
    margin_mult scales only the revenue rates (used by the stress test)."""
    revenue = c["interchange_rate"] * trans_amt + c["net_interest_margin"] * revolving_bal
    return margin_mult * revenue - c["annual_servicing_cost"]


def clv(trans_amt, revolving_bal, c, margin_mult=1.0):
    """Discounted margin over the horizon, assuming flat margin and end-of-year cash flows. Ignores churn on purpose:
    this is the value IF the customer stays; churn probability is applied separately (value at risk, targeting)."""
    return annual_margin(trans_amt, revolving_bal, c, margin_mult) * annuity_factor(c["discount_rate"], c["horizon_years"])


def build_customer_base():
    """One row per customer with the churn score and CLV: the input to steps 5-8."""
    cfg = load_config()
    c = cfg["clv"]
    df = load_data()
    scores = pd.read_csv(OUT / "scores.csv")
    base = df[[ID_COL, "Total_Trans_Amt", "Total_Revolving_Bal"]].merge(scores, on=ID_COL, validate="1:1")
    base["annual_margin"] = annual_margin(base["Total_Trans_Amt"], base["Total_Revolving_Bal"], c)
    base["clv"] = clv(base["Total_Trans_Amt"], base["Total_Revolving_Bal"], c)
    return base


def main():
    c = load_config()["clv"]
    base = build_customer_base()
    base.to_csv(OUT / "customer_base.csv", index=False)
    s = base["clv"]
    res = {"currency": "USD", "annuity_factor": round(annuity_factor(c["discount_rate"], c["horizon_years"]), 4),
           "mean_annual_margin": round(base["annual_margin"].mean(), 2),
           "clv_mean": round(s.mean(), 2), "clv_median": round(s.median(), 2),
           "clv_p10": round(s.quantile(0.1), 2), "clv_p90": round(s.quantile(0.9), 2),
           "clv_total_book": round(s.sum(), 0), "customers_negative_clv": int((s < 0).sum()),
           "clv_mean_churners": round(base.loc[base[TARGET] == 1, "clv"].mean(), 2),
           "clv_mean_stayers": round(base.loc[base[TARGET] == 0, "clv"].mean(), 2)}
    save_results("clv", res)
    print(res)


if __name__ == "__main__":
    main()
