"""Shared modelling pieces: split, the two pipelines, light XGBoost tuning, metrics, gains table."""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

from src.common import CATEGORICAL, TARGET

XGB_GRID = {"clf__max_depth": [3, 4, 5], "clf__learning_rate": [0.05, 0.1]}  # light tuning only: 6 combos


def split(df, seed):
    """Stratified 80/20 split: the 20% test set is touched only for final reporting."""
    return train_test_split(df, test_size=0.2, stratify=df[TARGET], random_state=seed)


def cv(seed):
    return StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)


def _prep(features, scale):
    cats = [c for c in features if c in CATEGORICAL]
    nums = [c for c in features if c not in CATEGORICAL]
    return ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), cats),
        ("num", StandardScaler() if scale else "passthrough", nums),
    ])


def make_lr(features, seed):
    return Pipeline([("prep", _prep(features, scale=True)),
                     ("clf", LogisticRegression(max_iter=5000, random_state=seed))])


def make_xgb(features, seed, **params):
    clf = XGBClassifier(n_estimators=300, subsample=0.8, colsample_bytree=0.8, eval_metric="logloss",
                        random_state=seed, n_jobs=4, **params)
    return Pipeline([("prep", _prep(features, scale=False)), ("clf", clf)])


def tune_xgb(X, y, features, seed):
    """5-fold CV grid search on the training set only; returns the best (unfitted params, CV AUC)."""
    gs = GridSearchCV(make_xgb(features, seed), XGB_GRID, scoring="roc_auc", cv=cv(seed), n_jobs=1)
    gs.fit(X, y)
    params = {k.replace("clf__", ""): v for k, v in gs.best_params_.items()}
    return params, gs.best_score_


def cv_auc(model, X, y, seed):
    p = cross_val_predict(model, X, y, cv=cv(seed), method="predict_proba")[:, 1]
    return roc_auc_score(y, p)


def top_decile_lift(y, p):
    y, p = np.asarray(y), np.asarray(p)
    n = int(np.ceil(len(p) * 0.1))
    top = np.argsort(-p, kind="stable")[:n]
    return y[top].mean() / y.mean()


def metrics(y, p):
    return {"auc": roc_auc_score(y, p), "pr_auc": average_precision_score(y, p),
            "top_decile_lift": top_decile_lift(y, p), "brier": brier_score_loss(y, p)}


def gains_table(y, p):
    """Decile 1 = the 10% of customers with the highest churn score."""
    d = pd.DataFrame({"y": np.asarray(y), "p": np.asarray(p)}).sort_values("p", ascending=False, kind="stable")
    d["decile"] = np.arange(len(d)) * 10 // len(d) + 1
    g = d.groupby("decile").agg(customers=("y", "size"), churners=("y", "sum"),
                                churn_rate=("y", "mean"), avg_score=("p", "mean"))
    g["cum_churners_captured_pct"] = g["churners"].cumsum() / g["churners"].sum()
    g["lift"] = g["churn_rate"] / d["y"].mean()
    return g.reset_index().round(4)
