"""Step 8: outputs/business_case.xlsx. The Assumptions sheet drives LIVE formulas on every other sheet."""
import re

import pandas as pd
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.workbook.defined_name import DefinedName

from src.common import ID_COL, OUT, ROOT, TARGET, load_config

F = "Arial"
INPUT = dict(font=Font(name=F, color="0000FF"), fill=PatternFill("solid", fgColor="FFFF00"))
BOLD = Font(name=F, bold=True)
USD, PCT, NUM = '$#,##0;($#,##0);"-"', '0.0%;(0.0%);"-"', '#,##0'

# (name, yaml section, key, number format, label)
INPUTS = [
    ("interchange_rate", "clv", "interchange_rate", PCT, "Interchange rate on spend"),
    ("nim", "clv", "net_interest_margin", PCT, "Net interest margin on revolving balance"),
    ("servicing_cost", "clv", "annual_servicing_cost", USD, "Annual servicing cost per account (USD)"),
    ("discount_rate", "clv", "discount_rate", PCT, "Discount rate"),
    ("horizon_years", "clv", "horizon_years", "0", "CLV horizon (years)"),
    ("save_rate", "campaign", "save_rate", PCT, "Save rate (share of would-be churners kept by the offer)"),
    ("offer_cost", "campaign", "offer_cost", USD, "Offer cost per targeted customer (USD)"),
    ("budget", "campaign", "budget", USD, "Fixed retention budget (USD)"),
    ("top_share", "campaign", "top_share", PCT, "Share targeted in 'top X% by churn probability'"),
]


def yaml_rationales():
    """One-line rationale per key, taken from the comments in config/assumptions.yaml (single source of truth)."""
    out = {}
    for line in (ROOT / "config" / "assumptions.yaml").read_text().splitlines():
        m = re.match(r"\s+(\w+):\s*[^#]+#\s*(.+)", line)
        if m:
            out[m.group(1)] = m.group(2).strip()
    return out


def name(wb, nm, ref):
    wb.defined_names[nm] = DefinedName(nm, attr_text=ref)


def widths(ws, w):
    for col, width in w.items():
        ws.column_dimensions[col].width = width


def assumptions_sheet(wb, cfg):
    ws = wb.active
    ws.title = "Assumptions"
    why = yaml_rationales()
    ws["A1"] = "Business case assumptions (USD). ASSUMPTIONS, NOT DATA: change the yellow cells and every sheet recalculates."
    ws["A1"].font = BOLD
    ws["A2"] = "Legend: blue on yellow = input you can change; black = formula. Example: set save rate to 10% and watch ROI on 'Strategies'."
    for c, h in zip("ABC", ["Assumption", "Value", "Rationale (from config/assumptions.yaml)"]):
        ws[f"{c}4"] = h
        ws[f"{c}4"].font = BOLD
    r = 5
    for nm, sec, key, fmt, label in INPUTS:
        ws[f"A{r}"], ws[f"B{r}"], ws[f"C{r}"] = label, cfg[sec][key], why.get(key, "")
        ws[f"B{r}"].number_format = fmt
        ws[f"B{r}"].font, ws[f"B{r}"].fill = INPUT["font"], INPUT["fill"]
        name(wb, nm, f"Assumptions!$B${r}")
        r += 1
    r += 1
    ws[f"A{r}"] = "Derived (formulas)"
    ws[f"A{r}"].font = BOLD
    ws[f"A{r+1}"] = "Annuity factor: PV of USD 1 a year over the horizon"
    ws[f"B{r+1}"] = "=(1-(1+discount_rate)^(-horizon_years))/discount_rate"
    ws[f"B{r+1}"].number_format = "0.0000"
    name(wb, "annuity", f"Assumptions!$B${r+1}")
    ws[f"A{r+2}"] = "Customers the budget can pay for"
    ws[f"B{r+2}"] = "=INT(budget/offer_cost)"
    ws[f"B{r+2}"].number_format = NUM
    name(wb, "budget_n", f"Assumptions!$B${r+2}")
    ws[f"A{r+4}"] = ("Formulas: annual margin = interchange x Total_Trans_Amt + NIM x Total_Revolving_Bal - servicing; "
                     "CLV = annual margin x annuity factor; expected gain = churn prob x save rate x CLV - offer cost.")
    ws[f"A{r+5}"] = ("Churn probabilities are out-of-fold model scores from src/models.py (pasted as data). "
                     "They do not depend on these assumptions.")
    widths(ws, {"A": 58, "B": 14, "C": 110})
    for row in ws.iter_rows():
        for c in row:
            if c.font != BOLD and c.font.color is None:
                c.font = Font(name=F)


def customers_sheet(wb, base):
    ws = wb.create_sheet("Customers")
    heads = [ID_COL, "Actual churn (1=yes)", "Churn probability (model)", "Total_Trans_Amt (USD)",
             "Total_Revolving_Bal (USD)", "Annual revenue (USD)", "Annual margin (USD)", "CLV 3y (USD)",
             "Value at risk (USD)", "Expected net gain (USD)", "Value-based target (1/0)",
             f"Top-share target (1/0)", "Budget target (1/0)"]
    ws.append(heads)
    for c in ws[1]:
        c.font, c.alignment = BOLD, Alignment(wrap_text=True)
    for i, row in enumerate(base.itertuples(index=False), start=2):
        ws.append([row[0], row[1], row[2], row[3], row[4],
                   f"=interchange_rate*D{i}+nim*E{i}", f"=F{i}-servicing_cost", f"=G{i}*annuity", f"=C{i}*H{i}",
                   f"=C{i}*save_rate*H{i}-offer_cost", f"=IF(J{i}>0,1,0)", f"=IF(C{i}>=top_cutoff,1,0)",
                   f"=IF(AND(K{i}=1,J{i}>=budget_cutoff),1,0)"])
    n = len(base) + 1
    fmts = {"C": "0.0000", "D": USD, "E": USD, "F": USD, "G": USD, "H": USD, "I": USD, "J": USD}
    for col, fmt in fmts.items():
        for c in ws[f"{col}2:{col}{n}"]:
            c[0].number_format = fmt
    ws.freeze_panes = "B2"
    widths(ws, {c: 15 for c in "ABCDEFGHIJKLM"})
    ws.row_dimensions[1].height = 45
    for col in "ABCDE":
        ws[f"{col}1"].comment = Comment("Data from the model pipeline (outputs/customer_base.csv), not a formula.", "pipeline")
    rng = lambda c: f"Customers!${c}$2:${c}${n}"
    for nm, c in {"actual": "B", "p": "C", "revenue": "F", "clv": "H", "gain": "J",
                  "vb_flag": "K", "top_flag": "L", "budget_flag": "M"}.items():
        name(wb, nm, rng(c))
    return n


def strategies_sheet(wb):
    ws = wb.create_sheet("Strategies")
    ws["A1"] = "Strategy comparison (USD). All cells are live formulas driven by the Assumptions sheet."
    ws["A1"].font = BOLD
    ws["A2"], ws["B2"] = "Top-share churn-probability cut-off", "=LARGE(p,ROUNDUP(COUNT(p)*top_share,0))"
    ws["A3"], ws["B3"] = "Budget: lowest expected gain still funded", "=IF(budget_n<1,1E+99,LARGE(gain,MIN(budget_n,COUNT(gain))))"
    ws["B2"].number_format, ws["B3"].number_format = "0.0000", USD
    name(wb, "top_cutoff", "Strategies!$B$2")
    name(wb, "budget_cutoff", "Strategies!$B$3")
    heads = ["Strategy", "Customers targeted", "Cost (USD)", "Value saved (USD, model probabilities)",
             "Net return (USD)", "ROI", "Value saved (USD, actual churn labels: check)"]
    ws.append([])
    ws.append(heads)
    for c in ws[5]:
        c.font, c.alignment = BOLD, Alignment(wrap_text=True)
    rows = [
        ("No campaign", "0", "0", "0"),
        ("Blanket (everyone)", "COUNT(p)", "SUMPRODUCT(p,clv)", "SUMPRODUCT(actual,clv)"),
        ("Top share by churn probability", "SUM(top_flag)", "SUMPRODUCT(top_flag,p,clv)", "SUMPRODUCT(top_flag,actual,clv)"),
        ("Value-based (gain > 0)", "SUM(vb_flag)", "SUMPRODUCT(vb_flag,p,clv)", "SUMPRODUCT(vb_flag,actual,clv)"),
        ("Value-based, within budget", "SUM(budget_flag)", "SUMPRODUCT(budget_flag,p,clv)", "SUMPRODUCT(budget_flag,actual,clv)"),
    ]
    for i, (lab, n, sv, sa) in enumerate(rows, start=6):
        ws.append([lab, f"={n}", f"=B{i}*offer_cost", f"=save_rate*{sv}", f"=D{i}-C{i}",
                   f'=IF(C{i}=0,"n/a",E{i}/C{i})', f"=save_rate*{sa}"])
        for col, fmt in zip("BCDEFG", [NUM, USD, USD, USD, PCT, USD]):
            ws[f"{col}{i}"].number_format = fmt
    ws["A12"] = ("Value saved = save rate x sum(churn probability x CLV) over targeted customers. "
                 "Cost = customers targeted x offer cost. ROI = net return / cost.")
    widths(ws, {"A": 42, "B": 14, "C": 14, "D": 22, "E": 16, "F": 10, "G": 24})
    ws.row_dimensions[5].height = 45


def stress_sheet(wb, cfg):
    ws = wb.create_sheet("Stress")
    ws["A1"] = ("Stress test (USD). The value-based list is chosen at the Assumptions-sheet values, "
                "then re-valued under each scenario.")
    ws["A1"].font = BOLD
    helpers = [("Customers on the value-based list", "=SUM(vb_flag)", NUM, "list_n"),
               ("Sum over list of churn prob x annual revenue", "=SUMPRODUCT(vb_flag,p,revenue)", USD, "list_prev"),
               ("Sum over list of churn prob", "=SUMPRODUCT(vb_flag,p)", "0.00", "list_p"),
               ("Break-even save rate, value-based list", "=list_n*offer_cost/SUMPRODUCT(vb_flag,p,clv)", PCT, None),
               ("Break-even save rate, value-based list, offer cost x1.5",
                "=list_n*offer_cost*1.5/SUMPRODUCT(vb_flag,p,clv)", PCT, None),
               ("Break-even save rate, blanket", "=COUNT(p)*offer_cost/SUMPRODUCT(p,clv)", PCT, None)]
    for r, (lab, f, fmt, nm) in enumerate(helpers, start=3):
        ws[f"A{r}"], ws[f"B{r}"] = lab, f
        ws[f"B{r}"].number_format = fmt
        if nm:
            name(wb, nm, f"Stress!$B${r}")
    heads = ["Save rate", "Offer cost multiplier", "Margin (revenue) multiplier", "Offer cost (USD)",
             "Value saved (USD)", "Cost (USD)", "Net return (USD)", "ROI"]
    hr = 11
    for c, h in zip("ABCDEFGH", heads):
        ws[f"{c}{hr}"] = h
        ws[f"{c}{hr}"].font, ws[f"{c}{hr}"].alignment = BOLD, Alignment(wrap_text=True)
    st = cfg["stress"]
    r = hr + 1
    for s in st["save_rates"]:
        for cm in st["offer_cost_multipliers"]:
            for mm in st["margin_multipliers"]:
                ws[f"A{r}"], ws[f"B{r}"], ws[f"C{r}"] = s, cm, mm
                for c in "ABC":
                    ws[f"{c}{r}"].font, ws[f"{c}{r}"].fill = INPUT["font"], INPUT["fill"]
                ws[f"D{r}"] = f"=offer_cost*B{r}"
                # sum(p x CLV_scenario) = annuity x (margin_mult x sum(p x revenue) - servicing x sum(p))
                ws[f"E{r}"] = f"=A{r}*annuity*(C{r}*list_prev-servicing_cost*list_p)"
                ws[f"F{r}"] = f"=list_n*D{r}"
                ws[f"G{r}"] = f"=E{r}-F{r}"
                ws[f"H{r}"] = f'=IF(F{r}=0,"n/a",G{r}/F{r})'
                for c, fmt in zip("ABCDEFGH", [PCT, "0.0x", "0.0x", USD, USD, USD, USD, PCT]):
                    ws[f"{c}{r}"].number_format = fmt
                r += 1
    widths(ws, {"A": 52, "B": 14, "C": 16, "D": 14, "E": 16, "F": 14, "G": 16, "H": 10})
    ws.row_dimensions[hr].height = 45


def main():
    cfg = load_config()
    base = pd.read_csv(OUT / "customer_base.csv")[[ID_COL, TARGET, "p_churn", "Total_Trans_Amt", "Total_Revolving_Bal"]]
    wb = Workbook()
    assumptions_sheet(wb, cfg)
    customers_sheet(wb, base)
    strategies_sheet(wb)
    stress_sheet(wb, cfg)
    for ws in wb.worksheets[1:]:
        for row in ws.iter_rows():
            for c in row:
                if c.value is not None and not c.font.bold and c.font.color is None:
                    c.font = Font(name=F)
    wb.calculation.fullCalcOnLoad = True  # openpyxl stores formulas without values; Excel computes them on open
    wb.save(OUT / "business_case.xlsx")
    print("wrote", OUT / "business_case.xlsx")


if __name__ == "__main__":
    main()
