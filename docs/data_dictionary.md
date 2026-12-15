# Data dictionary

Source: Kaggle "Credit Card customers" (`sakshigoyal7/credit-card-customers`), file `data/raw/BankChurners.csv`, licence CC0 (public domain).
One row per credit-card customer: 10,127 rows, 23 raw columns. It is a **single snapshot**, with no dates and no history.
Money columns are in **USD**, as given in the dataset, and are not converted.

## Columns removed before any analysis
| Column | Why removed |
|---|---|
| `Naive_Bayes_Classifier_..._1` and `..._2` | Outputs of someone else's churn model, built using the target. Keeping them would leak the answer into the features. Dropped in `src/common.py::load_data` (a test checks this). |
| `Attrition_Flag` | Replaced by `churn` (1 = "Attrited Customer", 0 = "Existing Customer"). |

## Columns
| Column | Type | Meaning | Used as model feature? |
|---|---|---|---|
| `CLIENTNUM` | int | Customer ID | **No**: an identifier, not behaviour (a test checks this) |
| `churn` | 0/1 | Target: 1 = customer closed the card (attrited) | Target |
| `Customer_Age` | int | Age in years | Yes |
| `Gender` | M/F | Gender | Yes |
| `Dependent_count` | int | Number of dependants | Yes |
| `Education_Level` | category | Highest education; 1,519 rows are "Unknown" | Yes ("Unknown" kept as its own level) |
| `Marital_Status` | category | Married / Single / Divorced; 749 "Unknown" | Yes ("Unknown" kept) |
| `Income_Category` | category | Annual income band (USD); 1,112 "Unknown" | Yes ("Unknown" kept) |
| `Card_Category` | category | Blue / Silver / Gold / Platinum (93% Blue) | Yes |
| `Months_on_book` | int | Tenure in months (13–56). 2,463 customers sit at exactly 36, which looks like a default fill value | Yes |
| `Total_Relationship_Count` | int | Number of products held with the bank (1–6) | Yes |
| `Months_Inactive_12_mon` | int | Months with no activity in the last 12 months | Yes |
| `Contacts_Count_12_mon` | int | Contacts with the bank in the last 12 months | Yes |
| `Credit_Limit` | USD | Card credit limit | Yes |
| `Total_Revolving_Bal` | USD | Balance carried over (revolving). 2,470 customers have 0 | Yes; also used in CLV |
| `Avg_Open_To_Buy` | USD | Unused credit. Exactly `Credit_Limit − Total_Revolving_Bal` on every row | **No**: adds no information |
| `Total_Amt_Chng_Q4_Q1` | ratio | Spend in Q4 ÷ spend in Q1 | Behaviour feature (leakage check) |
| `Total_Trans_Amt` | USD | Total spend over the last 12 months | Behaviour feature (leakage check); also used in CLV |
| `Total_Trans_Ct` | int | Number of transactions in the last 12 months | Behaviour feature (leakage check) |
| `Total_Ct_Chng_Q4_Q1` | ratio | Transaction count in Q4 ÷ count in Q1 | Behaviour feature (leakage check) |
| `Avg_Utilization_Ratio` | ratio | Revolving balance ÷ credit limit | Yes |

## Data quality (from `python -m src.audit`, see `outputs/results.json` → `audit`)
- No missing cells, no duplicate rows, no duplicate customer IDs.
- "Unknown" is a real level in three categorical columns. It is kept as its own category instead of being imputed, because "did not disclose" may itself carry signal.
- The churn rate is 16.07% (1,627 of 10,127), so the classes are imbalanced. This is why we report PR-AUC and lift, not only AUC.
- Segment tables (written with DuckDB SQL in `src/audit.py`) are in `outputs/tables/churn_by_*.csv`.

## What the dataset does NOT have (and why it matters)
- No timestamps: features and churn are observed at the same time (see the leakage check in `DECISIONS.md`).
- No revenue, cost or profit fields: all CLV inputs are assumptions (`config/assumptions.yaml`).
- No history of retention offers: the save rate is assumed, not measured.
