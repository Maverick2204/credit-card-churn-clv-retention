"""Writes RESULTS.md from outputs/results.json, so it can only contain numbers the code produced."""
from src.common import ROOT, load_results


def usd(x):
    return f"-${abs(x):,.0f}" if x < 0 else f"${x:,.0f}"


def pct(x, d=1):
    return "n/a" if x != x else f"{x*100:.{d}f}%"  # x != x catches NaN


def table(heads, rows):
    out = ["| " + " | ".join(heads) + " |", "|" + "---|" * len(heads)]
    return "\n" + "\n".join(out + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def build(R):
    a, m, c, sg, t, st, h = (R[k] for k in ("audit", "models", "clv", "segments", "targeting", "stress", "holdout"))
    camp = t["assumptions"]
    be = st["break_even_save_rate"]
    L = ["# Results",
         "",
         "Every number below is written by `src/report.py` from `outputs/results.json`, which the pipeline "
         "(`python -m src.run_all`) produces. Nothing is typed by hand. Money is in **USD**. CLV and the business case "
         "rest on **assumptions** in `config/assumptions.yaml`, not on data.",
         "",
         "## Data",
         f"- Customers: **{a['customers']:,}**; churners: {a['churners']:,}; churn rate: **{pct(a['churn_rate'], 2)}**",
         f"- Missing cells: {a['null_cells']}; duplicate rows: {a['duplicate_rows']}; duplicate IDs: {a['duplicate_ids']}",
         f"- Naive_Bayes columns dropped: {a['dropped_naive_bayes_columns']}",
         "- 'Unknown' values: " + ", ".join(f"{k} {v:,}" for k, v in a["unknown_counts"].items() if v),
         "",
         "## Model performance: leakage check (20% test set; CV = 5-fold on the 80% training set)",
         table(["Feature set", "Model", "Features", "CV AUC", "Test AUC", "Test PR-AUC", "Top-decile lift"],
               [[r["feature_set"], r["model"], r["n_features"], f"{r['cv_auc_train']:.4f}", f"{r['test_auc']:.4f}",
                 f"{r['test_pr_auc']:.4f}", f"{r['test_top_decile_lift']:.2f}x"] for r in R["leakage"]]),
         "",
         f"## Business-case model: XGBoost, `{m['feature_set']}` ({m['n_features']} features)",
         f"- Tuned parameters (5-fold CV on train): {m['xgb_params']}",
         f"- Champion by CV AUC: **{m['champion']}** ({m['cv_auc_train']})",
         table(["Test-set model", "AUC", "PR-AUC", "Top-decile lift", "Brier"],
               [[k, f"{v['auc']:.4f}", f"{v['pr_auc']:.4f}", f"{v['top_decile_lift']:.2f}x", f"{v['brier']:.4f}"]
                for k, v in m["test"].items()]),
         f"- Calibration: CV Brier raw {m['cv_brier_champion']['raw']:.4f} vs isotonic "
         f"{m['cv_brier_champion']['isotonic']:.4f}; calibrated model used: **{m['calibrated']}**",
         f"- Out-of-fold scores, all {a['customers']:,} customers (used in the business case): AUC "
         f"{m['full_book_oof']['auc']:.4f}, PR-AUC {m['full_book_oof']['pr_auc']:.4f}, top-decile lift "
         f"**{m['full_book_oof']['top_decile_lift']:.2f}x**, Brier {m['full_book_oof']['brier']:.4f}, mean score "
         f"{pct(m['full_book_oof_mean_p'], 2)} (actual churn {pct(a['churn_rate'], 2)})",
         f"- Top 5 SHAP drivers: {', '.join(m['top_shap_drivers'])}",
         "",
         "## CLV (3-year, discounted, USD; assumption-driven)",
         f"- Mean annual margin {usd(c['mean_annual_margin'])}; CLV mean **{usd(c['clv_mean'])}**, median "
         f"{usd(c['clv_median'])}, 10th-90th percentile {usd(c['clv_p10'])} to {usd(c['clv_p90'])}",
         f"- Customers with negative CLV: {c['customers_negative_clv']:,}; CLV of whole book {usd(c['clv_total_book'])}",
         "",
         "## Value at risk (churn probability x CLV, USD)",
         f"- Total: **{usd(sg['total_value_at_risk_usd'])}**",
         f"- Top 10% by churn probability ({sg['top10pct_by_churn_prob']['customers']:,} customers): "
         f"**{usd(sg['top10pct_by_churn_prob']['value_at_risk_usd'])}** = "
         f"{pct(sg['top10pct_by_churn_prob']['share_of_total_var'])} of total (actual churn "
         f"{pct(sg['top10pct_by_churn_prob']['actual_churn_rate'])})",
         f"- High-risk x high-CLV cell ({sg['high_risk_high_clv_cell']['customers']:,} customers): "
         f"{usd(sg['high_risk_high_clv_cell']['value_at_risk_usd'])} = "
         f"**{pct(sg['high_risk_high_clv_cell']['share_of_total_var'])}** of total",
         "",
         f"## Strategy comparison (save rate {pct(camp['save_rate'], 0)}, offer cost {usd(camp['offer_cost'])}, "
         f"budget {usd(camp['budget'])})",
         table(["Strategy", "Targeted", "Cost", "Value saved", "Net return", "ROI", "Value saved on actual churn labels", "Net return on actual labels"],
               [[s["strategy"], f"{s['customers_targeted']:,}", usd(s["cost_usd"]), usd(s["value_saved_usd"]),
                 f"**{usd(s['net_return_usd'])}**", pct(s["roi"]), usd(s["value_saved_actual_labels_usd"]),
                 usd(s["net_return_actual_labels_usd"])]
                for s in t["strategies"]]),
         "",
         "Value saved uses model probabilities (what the bank knows when it decides). The last two columns re-compute it "
         "with real churn outcomes as a check. They are lower for every strategy: customers who actually churned have "
         "lower CLV than the model's probabilities imply (their spend was already falling), and ranking by predicted "
         "gain also picks some customers whose risk the model over-states. Treat the model-based figures as optimistic.",
         "",
         "## Stress test (value-based list fixed at base assumptions, then re-valued)",
         table(["Save rate", "Offer cost", "Margin multiplier", "Net return (fixed list)", "ROI (fixed list)",
                "Targeted if re-optimised", "Net return if re-optimised"],
               [[pct(s["save_rate"], 0), f"${s['offer_cost_usd']:.2f}", s["margin_multiplier"], usd(s["fixed_list_net_usd"]),
                 pct(s["fixed_list_roi"]), f"{s['reoptimised_targeted']:,}", usd(s["reoptimised_net_usd"])]
                for s in st["scenarios"]]),
         "",
         f"- Fixed list positive in {st['scenarios_fixed_list_positive']} of {st['scenarios_total']} scenarios",
         f"- **Break-even save rate**, value-based list: **{pct(be['value_based_list_base'])}** "
         f"({pct(be['value_based_list_cost_x1.5'])} at 1.5x offer cost; {pct(be['value_based_list_actual_labels'])} "
         f"using actual churn labels); blanket: {pct(be['blanket_base'])}",
         "",
         "## Holdout test sizing (two-proportion test, 5% significance, 80% power)",
         table(["True save rate", "Control churn", "Treated churn", "Customers per arm"],
               [[pct(float(k.split("_")[-1]), 0), pct(v["control_churn"]), pct(v["treated_churn"]), f"{v['n_per_arm']:,}"]
                for k, v in h["by_save_rate"].items()]),
         ""]
    return "\n".join(L)


def main():
    (ROOT / "RESULTS.md").write_text(build(load_results()))
    print("wrote RESULTS.md")


if __name__ == "__main__":
    main()
