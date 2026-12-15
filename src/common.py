"""Paths, config and the one place the raw data is loaded and cleaned."""
import json
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "BankChurners.csv"
OUT = ROOT / "outputs"
TABLES = OUT / "tables"
FIGS = OUT / "figures"
RESULTS_JSON = OUT / "results.json"

ID_COL = "CLIENTNUM"
TARGET = "churn"
CATEGORICAL = ["Gender", "Education_Level", "Marital_Status", "Income_Category", "Card_Category"]


def load_config():
    with open(ROOT / "config" / "assumptions.yaml") as f:
        return yaml.safe_load(f)


def load_data():
    """Raw CSV -> clean frame. Drops the two leaked Naive_Bayes columns and adds churn = 1/0."""
    df = pd.read_csv(RAW)
    df = df.drop(columns=[c for c in df.columns if c.startswith("Naive_Bayes_Classifier")])
    df[TARGET] = (df["Attrition_Flag"] == "Attrited Customer").astype(int)
    return df.drop(columns=["Attrition_Flag"])


def feature_columns(df, cfg, with_behaviour):
    """Model inputs: everything except the ID and target; optionally without the behaviour features."""
    drop = {ID_COL, TARGET, "Avg_Open_To_Buy"}  # Avg_Open_To_Buy = Credit_Limit - Total_Revolving_Bal exactly
    if not with_behaviour:
        drop |= set(cfg["model"]["behaviour_features"])
    return [c for c in df.columns if c not in drop]


def save_results(section, values):
    """Merge one step's headline numbers into outputs/results.json (the only source for RESULTS.md)."""
    OUT.mkdir(exist_ok=True)
    data = json.loads(RESULTS_JSON.read_text()) if RESULTS_JSON.exists() else {}
    data[section] = values
    RESULTS_JSON.write_text(json.dumps(data, indent=2))


def load_results():
    return json.loads(RESULTS_JSON.read_text())
