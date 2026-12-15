"""Step 5: 3x3 grid of churn-risk tertile x CLV tertile with count, churn rate and value at risk (USD)."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.common import FIGS, OUT, TABLES, TARGET, load_config, save_results

LEVELS = ["Low", "Medium", "High"]


def add_tertiles(base):
    base = base.copy()
    base["risk_tertile"] = pd.qcut(base["p_churn"], 3, labels=LEVELS)
    base["clv_tertile"] = pd.qcut(base["clv"], 3, labels=LEVELS)
    base["value_at_risk"] = base["p_churn"] * base["clv"]
    return base


def grid(base):
    g = base.groupby(["risk_tertile", "clv_tertile"], observed=False).agg(
        customers=(TARGET, "size"), actual_churn_rate=(TARGET, "mean"), avg_churn_prob=("p_churn", "mean"),
        avg_clv_usd=("clv", "mean"), value_at_risk_usd=("value_at_risk", "sum")).reset_index()
    g["share_of_total_var"] = g["value_at_risk_usd"] / base["value_at_risk"].sum()
    return g.round(4)


def heatmap(g):
    var = g.pivot(index="risk_tertile", columns="clv_tertile", values="value_at_risk_usd").loc[LEVELS[::-1], LEVELS]
    n = g.pivot(index="risk_tertile", columns="clv_tertile", values="customers").loc[LEVELS[::-1], LEVELS]
    cr = g.pivot(index="risk_tertile", columns="clv_tertile", values="actual_churn_rate").loc[LEVELS[::-1], LEVELS]
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.imshow(var.clip(lower=0).values, cmap="Blues")
    vmax = var.values.max()
    for i in range(3):
        for j in range(3):
            v = var.values[i, j]
            ax.text(j, i, f"${v/1000:,.0f}K at risk\n{n.values[i, j]:,} customers\n{cr.values[i, j]:.0%} churned",
                    ha="center", va="center", fontsize=9, color="white" if v > 0.55 * vmax else "#191919")
    ax.set_xticks(range(3), [f"{l} CLV" for l in LEVELS])
    ax.set_yticks(range(3), [f"{l} risk" for l in LEVELS[::-1]])
    ax.set_title("Value at risk (USD) = churn probability x 3-year CLV", loc="left", fontsize=12)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    fig.tight_layout()
    fig.savefig(FIGS / "risk_value_grid.png", dpi=150)
    plt.close(fig)


def main():
    cfg = load_config()
    base = add_tertiles(pd.read_csv(OUT / "customer_base.csv"))
    g = grid(base)
    g.to_csv(TABLES / "risk_value_grid.csv", index=False)
    heatmap(g)

    n_top = int(np.ceil(len(base) * cfg["campaign"]["top_share"]))
    top = base.nlargest(n_top, "p_churn")
    total_var = base["value_at_risk"].sum()
    hh = g[(g.risk_tertile == "High") & (g.clv_tertile == "High")].iloc[0]
    res = {"total_value_at_risk_usd": round(total_var, 0),
           "top10pct_by_churn_prob": {"customers": n_top, "value_at_risk_usd": round(top["value_at_risk"].sum(), 0),
                                      "share_of_total_var": round(top["value_at_risk"].sum() / total_var, 4),
                                      "actual_churn_rate": round(top[TARGET].mean(), 4)},
           "high_risk_high_clv_cell": {"customers": int(hh.customers), "value_at_risk_usd": round(hh.value_at_risk_usd, 0),
                                       "share_of_total_var": round(hh.share_of_total_var, 4),
                                       "actual_churn_rate": round(hh.actual_churn_rate, 4)}}
    save_results("segments", res)
    print(g.to_string(index=False), "\n", res)


if __name__ == "__main__":
    main()
