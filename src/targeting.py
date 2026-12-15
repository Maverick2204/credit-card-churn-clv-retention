"""Step 6: targeting business case. Expected net gain per customer = p x save_rate x CLV - offer_cost (USD)."""
import numpy as np
import pandas as pd

from src.common import OUT, TABLES, TARGET, load_config, save_results


def expected_gain(p, clv, save_rate, offer_cost):
    return p * save_rate * clv - offer_cost


def evaluate(name, mask, p, clv, save_rate, offer_cost, actual=None):
    """Cost is paid for every targeted customer; value saved is the expected CLV kept from would-be churners."""
    mask = np.asarray(mask, dtype=bool)
    n = int(mask.sum())
    cost = n * offer_cost
    saved = float((np.asarray(p)[mask] * save_rate * np.asarray(clv)[mask]).sum())
    row = {"strategy": name, "customers_targeted": n, "cost_usd": cost, "value_saved_usd": saved,
           "net_return_usd": saved - cost, "roi": (saved - cost) / cost if cost else np.nan}
    if actual is not None:  # same sum using the real churn outcome instead of the model's probability
        row["value_saved_actual_labels_usd"] = float((np.asarray(actual)[mask] * save_rate * np.asarray(clv)[mask]).sum())
        row["net_return_actual_labels_usd"] = row["value_saved_actual_labels_usd"] - cost
    return row


def value_based_mask(p, clv, save_rate, offer_cost):
    return expected_gain(np.asarray(p), np.asarray(clv), save_rate, offer_cost) > 0


def budget_mask(p, clv, save_rate, offer_cost, budget):
    """Rank by expected gain; take customers while gain > 0 and the budget lasts."""
    gain = expected_gain(np.asarray(p), np.asarray(clv), save_rate, offer_cost)
    order = np.argsort(-gain, kind="stable")
    k = min(int(budget // offer_cost), int((gain > 0).sum()))
    mask = np.zeros(len(gain), dtype=bool)
    mask[order[:k]] = True
    return mask


def top_share_mask(p, share):
    p = np.asarray(p)
    n = int(np.ceil(len(p) * share))
    mask = np.zeros(len(p), dtype=bool)
    mask[np.argsort(-p, kind="stable")[:n]] = True
    return mask


def strategy_table(base, camp):
    p, clv, y = base["p_churn"].values, base["clv"].values, base[TARGET].values
    s, c = camp["save_rate"], camp["offer_cost"]
    masks = {
        "No campaign": np.zeros(len(p), dtype=bool),
        "Blanket (everyone)": np.ones(len(p), dtype=bool),
        f"Top {camp['top_share']:.0%} by churn probability": top_share_mask(p, camp["top_share"]),
        "Value-based (gain > 0)": value_based_mask(p, clv, s, c),
        f"Value-based, budget ${camp['budget']:,.0f}": budget_mask(p, clv, s, c, camp["budget"]),
    }
    return pd.DataFrame([evaluate(k, m, p, clv, s, c, y) for k, m in masks.items()]), masks


def main():
    cfg = load_config()
    base = pd.read_csv(OUT / "customer_base.csv")
    table, masks = strategy_table(base, cfg["campaign"])
    table.round(4).to_csv(TABLES / "strategy_comparison.csv", index=False)
    vb = masks["Value-based (gain > 0)"]
    res = {"assumptions": cfg["campaign"], "strategies": table.round(4).to_dict(orient="records"),
           "value_based_profile": {"avg_churn_prob": round(base.loc[vb, "p_churn"].mean(), 4),
                                   "avg_clv_usd": round(base.loc[vb, "clv"].mean(), 2),
                                   "actual_churn_rate": round(base.loc[vb, TARGET].mean(), 4),
                                   "overlap_with_top10_risk": int((vb & masks[list(masks)[2]]).sum())}}
    save_results("targeting", res)
    pd.set_option("display.width", 200)
    print(table.round(2).to_string(index=False), "\n", res["value_based_profile"])


if __name__ == "__main__":
    main()
