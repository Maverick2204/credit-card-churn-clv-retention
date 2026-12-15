"""Step 3: baseline LR vs XGBoost on the deployable feature set; calibration; SHAP; scores for every customer."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
import xgboost as xgb
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.metrics import brier_score_loss
from sklearn.model_selection import cross_val_predict

from src.common import FIGS, ID_COL, OUT, TABLES, TARGET, feature_columns, load_config, load_data, save_results
from src.modeling import cv, cv_auc, gains_table, make_lr, make_xgb, metrics, split, tune_xgb

BLUE, ORANGE, AQUA, INK, GREY = "#257de0", "#f47230", "#00b894", "#191919", "#666666"


def calibrated(model, seed):
    """Isotonic calibration fitted on 5 internal folds, so the calibrator never sees its own training rows."""
    return CalibratedClassifierCV(model, method="isotonic", cv=cv(seed))


def style(ax, title, xlabel, ylabel):
    ax.set_title(title, loc="left", color=INK, fontsize=12)
    ax.set_xlabel(xlabel, color=GREY)
    ax.set_ylabel(ylabel, color=GREY)
    ax.grid(color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def fit_final(df, feats, cfg):
    """Pick LR or XGBoost by CV AUC on train, then calibrate if CV Brier improves. Returns everything step 3 reports."""
    seed = cfg["seed"]
    train, test = split(df, seed)
    Xtr, ytr, Xte, yte = train[feats], train[TARGET], test[feats], test[TARGET]
    params, _ = tune_xgb(Xtr, ytr, feats, seed)
    cands = {"logistic_regression": make_lr(feats, seed), "xgboost": make_xgb(feats, seed, **params)}
    cv_aucs = {k: cv_auc(m, Xtr, ytr, seed) for k, m in cands.items()}
    champ = max(cv_aucs, key=cv_aucs.get)

    # Calibration decision is made on out-of-fold training predictions, never on the test set.
    oof_raw = cross_val_predict(cands[champ], Xtr, ytr, cv=cv(seed), method="predict_proba")[:, 1]
    oof_cal = cross_val_predict(calibrated(cands[champ], seed), Xtr, ytr, cv=cv(seed), method="predict_proba")[:, 1]
    brier_cv = {"raw": brier_score_loss(ytr, oof_raw), "isotonic": brier_score_loss(ytr, oof_cal)}
    use_cal = brier_cv["isotonic"] < brier_cv["raw"]

    test_p = {}
    for k, m in cands.items():
        test_p[k] = m.fit(Xtr, ytr).predict_proba(Xte)[:, 1]
    test_p[champ + "_calibrated"] = calibrated(cands[champ], seed).fit(Xtr, ytr).predict_proba(Xte)[:, 1]
    final_model = calibrated(cands[champ], seed) if use_cal else cands[champ]
    return dict(train=train, test=test, params=params, cands=cands, cv_aucs=cv_aucs, champ=champ,
                brier_cv=brier_cv, use_cal=use_cal, test_p=test_p, final_model=final_model)


def oof_scores(df, feats, model, seed):
    """Out-of-fold churn probability for EVERY customer: each score comes from a model that never saw that customer."""
    return cross_val_predict(model, df[feats], df[TARGET], cv=cv(seed), method="predict_proba")[:, 1]


def reliability_plot(yte, test_p):
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.plot([0, 1], [0, 1], ls="--", color=GREY, lw=1, label="Perfectly calibrated")
    for (name, p), c in zip(test_p.items(), (BLUE, ORANGE, AQUA)):
        frac, mean = calibration_curve(yte, p, n_bins=10, strategy="quantile")
        ax.plot(mean, frac, marker="o", ms=5, lw=2, color=c,
                label=f"{name.replace('_', ' ')} (Brier {brier_score_loss(yte, p):.3f})")
    style(ax, "Reliability on the 20% test set", "Predicted churn probability (10 equal-size bins)",
          "Actual churn rate")
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(FIGS / "reliability_curve.png", dpi=150)
    plt.close(fig)


def shap_analysis(r, feats):
    """SHAP on the uncalibrated XGBoost (calibration is monotone, so it does not change who the drivers are)."""
    pipe = r["cands"]["xgboost"]  # already fitted on train in fit_final
    prep, clf = pipe.named_steps["prep"], pipe.named_steps["clf"]
    Xte = r["test"][feats]
    Xt = prep.transform(Xte)
    Xt = Xt.toarray() if hasattr(Xt, "toarray") else Xt
    names = prep.get_feature_names_out()
    # XGBoost's built-in TreeSHAP (shap.TreeExplainer cannot parse XGBoost 3.x models); last column is the bias.
    sv = clf.get_booster().predict(xgb.DMatrix(Xt), pred_contribs=True)[:, :-1]
    # Map each one-hot column back to its source feature so drivers read in business terms.
    source = [n.split("__", 1)[1] for n in names]
    source = [next(f for f in feats if s == f or s.startswith(f + "_")) for s in source]
    imp = (pd.DataFrame(np.abs(sv), columns=source).T.groupby(level=0).sum().T.mean()
           .sort_values(ascending=False).rename("mean_abs_shap").reset_index().rename(columns={"index": "feature"}))
    imp.round(4).to_csv(TABLES / "shap_global_importance.csv", index=False)

    fig, ax = plt.subplots(figsize=(7, 5))
    top = imp.head(10).iloc[::-1]
    ax.barh(top["feature"], top["mean_abs_shap"], color=BLUE, height=0.6)
    style(ax, "Global churn drivers (XGBoost, mean |SHAP|)", "Mean |SHAP value| (log-odds of churn)", "")
    fig.tight_layout()
    fig.savefig(FIGS / "shap_global.png", dpi=150)
    plt.close(fig)

    shap.summary_plot(sv, Xt, feature_names=[n.split("__", 1)[1] for n in names], show=False, max_display=12)
    plt.tight_layout()
    plt.savefig(FIGS / "shap_beeswarm.png", dpi=150)
    plt.close()

    # Three example test customers: highest risk, closest to 50/50, lowest risk.
    p = r["test_p"]["xgboost"]
    picks = {"high_risk": int(np.argmax(p)), "borderline": int(np.argmin(np.abs(p - 0.5))), "low_risk": int(np.argmin(p))}
    rows = []
    for label, i in picks.items():
        contrib = pd.Series(sv[i], index=source).groupby(level=0).sum()
        for f in contrib.abs().sort_values(ascending=False).index[:5]:
            rows.append({"example": label, "CLIENTNUM": int(r["test"][ID_COL].iloc[i]),
                         "xgb_churn_prob": round(float(p[i]), 4), "actual_churn": int(r["test"][TARGET].iloc[i]),
                         "feature": f, "value": Xte[f].iloc[i], "shap_log_odds": round(float(contrib[f]), 4)})
    ex = pd.DataFrame(rows)
    ex.to_csv(TABLES / "shap_examples.csv", index=False)
    return imp, ex


def main():
    cfg = load_config()
    seed = cfg["seed"]
    df = load_data()
    fs = cfg["model"]["business_case_feature_set"]
    feats = feature_columns(df, cfg, with_behaviour=(fs == "with_behaviour"))
    r = fit_final(df, feats, cfg)
    yte = r["test"][TARGET]

    test_metrics = {k: {m: round(v, 4) for m, v in metrics(yte, p).items()} for k, p in r["test_p"].items()}
    for k in ("logistic_regression", "xgboost"):
        gains_table(yte, r["test_p"][k]).to_csv(TABLES / f"gains_test_{k}.csv", index=False)
    reliability_plot(yte, r["test_p"])
    imp, ex = shap_analysis(r, feats)

    # Scores for the business case: out-of-fold over all customers with the chosen (calibrated) model.
    p_all = oof_scores(df, feats, r["final_model"], seed)
    other = "with_behaviour" if fs == "without_behaviour" else "without_behaviour"
    feats_o = feature_columns(df, cfg, with_behaviour=(other == "with_behaviour"))
    params_o, _ = tune_xgb(r["train"][feats_o], r["train"][TARGET], feats_o, seed)
    p_other = oof_scores(df, feats_o, calibrated(make_xgb(feats_o, seed, **params_o), seed), seed)
    scores = pd.DataFrame({ID_COL: df[ID_COL], TARGET: df[TARGET], "p_churn": p_all, f"p_churn_{other}": p_other})
    scores.to_csv(OUT / "scores.csv", index=False)
    gains_table(df[TARGET], p_all).to_csv(TABLES / "gains_full_book_oof.csv", index=False)
    oof = metrics(df[TARGET], p_all)

    res = {"feature_set": fs, "n_features": len(feats), "xgb_params": r["params"],
           "cv_auc_train": {k: round(v, 4) for k, v in r["cv_aucs"].items()}, "champion": r["champ"],
           "cv_brier_champion": {k: round(v, 4) for k, v in r["brier_cv"].items()},
           "calibrated": bool(r["use_cal"]), "test": test_metrics,
           "full_book_oof": {k: round(v, 4) for k, v in oof.items()},
           "full_book_oof_mean_p": round(float(p_all.mean()), 4),
           "top_shap_drivers": imp.head(5)["feature"].tolist()}
    save_results("models", res)
    print(pd.DataFrame(test_metrics).T, "\n", res, "\n", imp.head(10), "\n", ex.to_string(index=False))


if __name__ == "__main__":
    main()
