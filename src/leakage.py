"""Step 2: leakage check. Train LR and XGBoost with and without the behaviour features; report both."""
import pandas as pd

from src.common import TABLES, TARGET, feature_columns, load_config, load_data, save_results
from src.modeling import cv_auc, make_lr, make_xgb, metrics, split, tune_xgb


def main():
    cfg = load_config()
    seed = cfg["seed"]
    df = load_data()
    train, test = split(df, seed)
    rows = []
    for with_beh in (True, False):
        feats = feature_columns(df, cfg, with_beh)
        params, _ = tune_xgb(train[feats], train[TARGET], feats, seed)
        for name, model in (("logistic_regression", make_lr(feats, seed)),
                            ("xgboost", make_xgb(feats, seed, **params))):
            cv = cv_auc(model, train[feats], train[TARGET], seed)
            model.fit(train[feats], train[TARGET])
            m = metrics(test[TARGET], model.predict_proba(test[feats])[:, 1])
            rows.append({"feature_set": "with_behaviour" if with_beh else "without_behaviour",
                         "model": name, "n_features": len(feats), "cv_auc_train": cv,
                         "test_auc": m["auc"], "test_pr_auc": m["pr_auc"],
                         "test_top_decile_lift": m["top_decile_lift"],
                         "xgb_params": str(params) if name == "xgboost" else ""})
    out = pd.DataFrame(rows).round(4)
    out.to_csv(TABLES / "leakage_check.csv", index=False)
    print(out.to_string(index=False))
    save_results("leakage", out.to_dict(orient="records"))


if __name__ == "__main__":
    main()
