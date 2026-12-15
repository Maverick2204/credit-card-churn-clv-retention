"""One entry point: python -m src.run_all. Runs every step in order; each step reads the previous step's outputs."""
import warnings

from src import audit, clv, deck, excel, holdout, leakage, models, report, segments, stress, targeting
from src.common import FIGS, TABLES

warnings.filterwarnings("ignore")

STEPS = [("1 data audit", audit), ("2 leakage check", leakage), ("3 models", models), ("4 CLV", clv),
         ("5 segmentation", segments), ("6 targeting", targeting), ("7 stress test", stress),
         ("holdout sizing", holdout), ("8 Excel business case", excel), ("9 CXO deck", deck),
         ("RESULTS.md", report)]


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    FIGS.mkdir(parents=True, exist_ok=True)
    for name, mod in STEPS:
        print(f"\n=== Step {name} ===")
        mod.main()
    print("\nDone. See RESULTS.md and outputs/.")


if __name__ == "__main__":
    main()
