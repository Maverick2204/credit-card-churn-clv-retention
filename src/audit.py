"""Step 1: data audit. Shape, nulls, 'Unknown' categories, duplicates, churn rate, SQL segment tables."""
import duckdb
import pandas as pd

from src.common import CATEGORICAL, ID_COL, RAW, TABLES, load_data, save_results

SEGMENT_SQL = {
    "churn_by_card_category": """
        SELECT Card_Category, COUNT(*) AS customers, CAST(SUM(churn) AS INTEGER) AS churners,
               ROUND(AVG(churn), 4) AS churn_rate
        FROM df GROUP BY Card_Category ORDER BY customers DESC""",
    "churn_by_income": """
        SELECT Income_Category, COUNT(*) AS customers, CAST(SUM(churn) AS INTEGER) AS churners,
               ROUND(AVG(churn), 4) AS churn_rate
        FROM df GROUP BY Income_Category
        ORDER BY CASE Income_Category WHEN 'Less than $40K' THEN 1 WHEN '$40K - $60K' THEN 2
                 WHEN '$60K - $80K' THEN 3 WHEN '$80K - $120K' THEN 4 WHEN '$120K +' THEN 5 ELSE 6 END""",
    "churn_by_tenure_band": """
        SELECT CASE WHEN Months_on_book < 24 THEN '1: <24 months'
                    WHEN Months_on_book < 36 THEN '2: 24-35 months'
                    WHEN Months_on_book < 48 THEN '3: 36-47 months'
                    ELSE '4: 48+ months' END AS tenure_band,
               COUNT(*) AS customers, CAST(SUM(churn) AS INTEGER) AS churners, ROUND(AVG(churn), 4) AS churn_rate
        FROM df GROUP BY tenure_band ORDER BY tenure_band""",
    "churn_by_relationship_count": """
        SELECT Total_Relationship_Count AS products_held, COUNT(*) AS customers,
               CAST(SUM(churn) AS INTEGER) AS churners, ROUND(AVG(churn), 4) AS churn_rate
        FROM df GROUP BY products_held ORDER BY products_held""",
    "churn_by_months_inactive": """
        SELECT Months_Inactive_12_mon AS months_inactive, COUNT(*) AS customers,
               CAST(SUM(churn) AS INTEGER) AS churners, ROUND(AVG(churn), 4) AS churn_rate
        FROM df GROUP BY months_inactive ORDER BY months_inactive""",
}


def main():
    raw_cols = pd.read_csv(RAW, nrows=0).columns
    df = load_data()
    con = duckdb.connect()
    con.register("df", df)

    nulls = int(df.isna().sum().sum())
    dup_rows = int(df.duplicated().sum())
    dup_ids = int(df[ID_COL].duplicated().sum())
    unknown = {c: int((df[c] == "Unknown").sum()) for c in CATEGORICAL}
    overall = con.sql("SELECT COUNT(*) n, SUM(churn) churners, AVG(churn) rate FROM df").fetchone()

    for name, sql in SEGMENT_SQL.items():
        con.sql(sql).df().to_csv(TABLES / f"{name}.csv", index=False)
        print(f"\n{name}\n", con.sql(sql).df().to_string(index=False))

    pd.DataFrame({"column": list(unknown), "unknown_count": list(unknown.values())}).to_csv(
        TABLES / "unknown_categories.csv", index=False)
    df.describe().T.round(3).to_csv(TABLES / "numeric_summary.csv")

    res = {
        "raw_columns": len(raw_cols),
        "dropped_naive_bayes_columns": int(sum(c.startswith("Naive_Bayes") for c in raw_cols)),
        "customers": int(overall[0]),
        "columns_after_cleaning": df.shape[1],
        "churners": int(overall[1]),
        "churn_rate": round(float(overall[2]), 4),
        "null_cells": nulls,
        "duplicate_rows": dup_rows,
        "duplicate_ids": dup_ids,
        "unknown_counts": unknown,
    }
    save_results("audit", res)
    print("\n", res)


if __name__ == "__main__":
    main()
