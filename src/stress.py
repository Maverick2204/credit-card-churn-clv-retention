"""Step 7: stress test. Save rate x offer cost x margin. The target list is chosen at BASE assumptions and then
re-valued under each scenario: that is the real risk (we commit to a list, then reality differs)."""
import itertools

import pandas as pd

from src.clv import clv
from src.common import OUT, TABLES, TARGET, load_config, save_results
from src.targeting import evaluate, value_based_mask


def break_even_save_rate(p, clv_values, mask, offer_cost):
    """Save rate at which value saved = cost for a fixed list: n x cost / sum(p x CLV)."""
    return mask.sum() * offer_cost / (p[mask] * clv_values[mask]).sum()


def main():
    cfg = load_config()
    camp, st = cfg["campaign"], cfg["stress"]
    base = pd.read_csv(OUT / "customer_base.csv")
    p, y = base["p_churn"].values, base[TARGET].values
    fixed = value_based_mask(p, base["clv"].values, camp["save_rate"], camp["offer_cost"])

    rows = []
    for s, cm, mm in itertools.product(st["save_rates"], st["offer_cost_multipliers"], st["margin_multipliers"]):
        cost = camp["offer_cost"] * cm
        clv_s = clv(base["Total_Trans_Amt"].values, base["Total_Revolving_Bal"].values, cfg["clv"], margin_mult=mm)
        f = evaluate("fixed", fixed, p, clv_s, s, cost)
        r = evaluate("reopt", value_based_mask(p, clv_s, s, cost), p, clv_s, s, cost)
        rows.append({"save_rate": s, "offer_cost_usd": cost, "margin_multiplier": mm,
                     "fixed_list_targeted": f["customers_targeted"], "fixed_list_net_usd": f["net_return_usd"],
                     "fixed_list_roi": f["roi"], "reoptimised_targeted": r["customers_targeted"],
                     "reoptimised_net_usd": r["net_return_usd"], "reoptimised_roi": r["roi"]})
    grid = pd.DataFrame(rows).round(4)
    grid.to_csv(TABLES / "stress_test.csv", index=False)

    be = {"value_based_list_base": break_even_save_rate(p, base["clv"].values, fixed, camp["offer_cost"]),
          "value_based_list_cost_x1.5": break_even_save_rate(p, base["clv"].values, fixed, camp["offer_cost"] * 1.5),
          "value_based_list_actual_labels": break_even_save_rate(y.astype(float), base["clv"].values, fixed,
                                                                 camp["offer_cost"]),
          "blanket_base": break_even_save_rate(p, base["clv"].values, base["clv"].notna().values, camp["offer_cost"])}
    worst = grid.loc[grid["fixed_list_net_usd"].idxmin()]
    res = {"scenarios": grid.to_dict(orient="records"),
           "break_even_save_rate": {k: round(float(v), 6) for k, v in be.items()},
           "scenarios_fixed_list_positive": int((grid["fixed_list_net_usd"] > 0).sum()),
           "scenarios_total": len(grid),
           "worst_case_fixed_list": worst.to_dict()}
    save_results("stress", res)
    pd.set_option("display.width", 200)
    print(grid.to_string(index=False), "\n", res["break_even_save_rate"], res["scenarios_fixed_list_positive"])


if __name__ == "__main__":
    main()
