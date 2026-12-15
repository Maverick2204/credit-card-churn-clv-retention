"""Step 9: outputs/cxo_summary.pptx, 5 slides. Every number is read from outputs/results.json."""
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_TICK_LABEL_POSITION
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

import pandas as pd

from src.common import OUT, TABLES, load_results

NAVY, WHITE, INK, GREY = RGBColor(0x1E, 0x27, 0x61), RGBColor(0xFF, 0xFF, 0xFF), RGBColor(0x19, 0x19, 0x19), RGBColor(0x66, 0x66, 0x66)
ACCENT, MUTED, LIGHT, RED = RGBColor(0xF4, 0x72, 0x30), RGBColor(0xB8, 0xC0, 0xCC), RGBColor(0xEE, 0xF1, 0xF6), RGBColor(0xC0, 0x39, 0x2B)
BLUES = ["F7FBFF", "DEEBF7", "C6DBEF", "9ECAE1", "6BAED6", "4292C6", "2171B5", "08519C", "08306B"]
FONT = "Arial"


def usd(x):
    sign = "-" if x < 0 else ""
    x = abs(x)
    return f"{sign}${x/1000:,.1f}K" if x >= 1000 else f"{sign}${x:,.0f}"


def pct(x, d=0):
    return f"{x*100:.{d}f}%"


def text(slide, x, y, w, h, runs, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    """runs: a string, or a list of paragraphs; each paragraph a string or list of (text, {size,color,bold})."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap, tf.vertical_anchor = True, anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    paras = [runs] if isinstance(runs, str) else runs
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(8)
        for t, o in ([(para, {})] if isinstance(para, str) else para):
            r = p.add_run()
            r.text = t
            r.font.name, r.font.size = FONT, Pt(o.get("size", size))
            r.font.bold, r.font.color.rgb = o.get("bold", bold), o.get("color", color)
    return tb


def title(slide, t, color=NAVY):
    text(slide, 0.6, 0.45, 12.1, 1.1, t, size=28, color=color, bold=True, anchor=MSO_ANCHOR.TOP)


def footer(slide, t, color=GREY):
    text(slide, 0.6, 6.95, 12.1, 0.35, t, size=10, color=color)


def box(slide, x, y, w, h, fill):
    s = slide.shapes.add_shape(1, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    s.shadow.inherit = False
    return s


def cell(c, t, size=12, bold=False, color=INK, fill=None, align=PP_ALIGN.LEFT):
    c.text = ""
    for i, line in enumerate(t.split("\n")):  # one paragraph per line so every line keeps the alignment
        p = c.text_frame.paragraphs[0] if i == 0 else c.text_frame.add_paragraph()
        p.alignment = align
        r = p.add_run()
        r.text = line
        r.font.name, r.font.size, r.font.bold, r.font.color.rgb = FONT, Pt(size), bold, color
    c.vertical_anchor = MSO_ANCHOR.MIDDLE
    c.margin_left = c.margin_right = Inches(0.08)
    c.fill.solid()
    c.fill.fore_color.rgb = fill or WHITE


def slide1(prs, R):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = NAVY
    t = R["targeting"]
    vb = next(x for x in t["strategies"] if x["strategy"].startswith("Value-based (gain"))
    bl = next(x for x in t["strategies"] if x["strategy"].startswith("Blanket"))
    title(s, f"Offer retention to {vb['customers_targeted']:,} customers, not everyone: expected net return "
             f"{usd(vb['net_return_usd'])} on {usd(vb['cost_usd'])} spent ({pct(vb['roi'])} ROI)", color=WHITE)
    stats = [(f"{vb['customers_targeted']:,}", f"customers targeted\n({pct(vb['customers_targeted']/R['audit']['customers'], 1)} of the base)"),
             (usd(vb["value_saved_usd"]), "expected 3-year value saved\n(USD, discounted)"),
             (usd(vb["net_return_usd"]), f"expected net return\nvs {usd(bl['net_return_usd'])} for a blanket offer"),
             (pct(R["stress"]["break_even_save_rate"]["value_based_list_base"], 1), "break-even save rate\n(assumed: 20%)")]
    for i, (big, small) in enumerate(stats):
        x = 0.6 + i * 3.1
        text(s, x, 2.5, 2.8, 1.2, big, size=48, color=WHITE, bold=True)
        text(s, x, 3.7, 2.8, 1.0, small.split("\n"), size=14, color=MUTED)
    text(s, 0.6, 5.2, 12.1, 1.2,
         [f"Who: customers whose churn probability x save rate x CLV exceeds the {usd(t['assumptions']['offer_cost'])} offer cost. "
          f"Base: {R['audit']['customers']:,} card customers, {pct(R['audit']['churn_rate'], 1)} churned."],
         size=16, color=WHITE)
    footer(s, "All money in USD. Expected values use model probabilities and ASSUMED economics (interchange, interest margin, "
              "save rate, offer cost); see outputs/business_case.xlsx.", color=MUTED)
    s.notes_slide.notes_text_frame.text = (
        "The answer: target a value-ranked list, not everyone and not just the riskiest. "
        f"Check on actual outcomes: the same list saves {usd(vb['value_saved_actual_labels_usd'])} using real churn labels, "
        f"so the net return would be about {usd(vb['value_saved_actual_labels_usd'] - vb['cost_usd'])}. Still positive, but smaller.")


def slide2(prs, R):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    g = pd.read_csv(TABLES / "risk_value_grid.csv")
    hh = R["segments"]["high_risk_high_clv_cell"]
    top = R["segments"]["top10pct_by_churn_prob"]
    title(s, f"Target high-risk, high-value customers: {hh['customers']:,} customers hold "
             f"{pct(hh['share_of_total_var'])} of the value at risk")
    levels = ["High", "Medium", "Low"]
    tbl = s.shapes.add_table(4, 4, Inches(0.6), Inches(1.9), Inches(7.6), Inches(4.45)).table
    tbl.columns[0].width = Inches(1.6)
    for j in range(1, 4):
        tbl.columns[j].width = Inches(2.0)
    cell(tbl.cell(0, 0), "Churn risk  /  CLV", 12, True, GREY, LIGHT)
    for j, c in enumerate(["Low", "Medium", "High"], start=1):
        cell(tbl.cell(0, j), f"{c} CLV", 13, True, INK, LIGHT, PP_ALIGN.CENTER)
    vmax = g["value_at_risk_usd"].max()
    for i, rk in enumerate(levels, start=1):
        cell(tbl.cell(i, 0), f"{rk} risk", 13, True, INK, LIGHT)
        for j, cv in enumerate(["Low", "Medium", "High"], start=1):
            row = g[(g.risk_tertile == rk) & (g.clv_tertile == cv)].iloc[0]
            k = min(8, int(max(row.value_at_risk_usd, 0) / vmax * 8))
            dark = k >= 5
            cell(tbl.cell(i, j), f"{usd(row.value_at_risk_usd)} at risk\n{int(row.customers):,} customers\n"
                                 f"{pct(row.actual_churn_rate)} churned", 13, i == 1 and j == 3,
                 WHITE if dark else INK, RGBColor.from_string(BLUES[k]), PP_ALIGN.CENTER)
    tbl.rows[0].height = Inches(0.55)
    for r in range(1, 4):
        tbl.rows[r].height = Inches(1.3)
    text(s, 8.7, 1.9, 4.0, 4.6, [
        [(f"{pct(hh['share_of_total_var'])}", {"size": 40, "bold": True, "color": NAVY})],
        f"of value at risk sits in the top-right cell: {hh['customers']:,} customers ({pct(hh['customers']/R['audit']['customers'], 1)} of the base).",
        [(f"{pct(top['share_of_total_var'])}", {"size": 40, "bold": True, "color": GREY})],
        f"is all the top 10% riskiest customers hold. {pct(top['actual_churn_rate'])} of them churned, but many are low-value: "
        "risk alone is the wrong ranking."], size=15)
    footer(s, "Value at risk = churn probability x 3-year CLV (USD). Tertiles of out-of-fold model probability and of CLV; "
              "CLV built from assumed interchange, interest margin and servicing cost.")
    s.notes_slide.notes_text_frame.text = (
        "Read the grid top-right first. High-risk, low-CLV customers churn most but are worth little; "
        "a retention dollar spent there mostly buys back low-margin accounts.")


def slide3(prs, R):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    st = R["targeting"]["strategies"]
    vb = next(x for x in st if x["strategy"].startswith("Value-based (gain"))
    bl = next(x for x in st if x["strategy"].startswith("Blanket"))
    title(s, f"Value-based targeting earns {usd(vb['net_return_usd'])}; a blanket offer loses {usd(-bl['net_return_usd'])}")
    names = ["No campaign", "Blanket", "Top 10% risk", "Value-based", f"Value-based,\n{usd(R['targeting']['assumptions']['budget'])} budget"]
    cd = CategoryChartData()
    cd.categories = names
    cd.add_series("Net return (USD)", [round(x["net_return_usd"]) for x in st])
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(1.8), Inches(6.6), Inches(4.9), cd)
    ch = gf.chart
    ch.has_legend = False
    ch.has_title = True
    ch.chart_title.text_frame.text = "Expected net return by strategy (USD)"
    ch.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(14)
    ch.chart_title.text_frame.paragraphs[0].runs[0].font.name = FONT
    plot = ch.plots[0]
    plot.gap_width = 60
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format, dl.number_format_is_linked = '$#,##0;-$#,##0', False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size, dl.font.name = Pt(12), FONT
    ser = plot.series[0]
    ser.invert_if_negative = False
    for i, x in enumerate(st):
        pt = ser.points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = ACCENT if x["strategy"].startswith("Value-based") else MUTED
    ch.value_axis.has_major_gridlines = True
    ch.value_axis.major_gridlines.format.line.color.rgb = RGBColor(0xE6, 0xE6, 0xE6)
    ch.value_axis.tick_labels.font.size = ch.category_axis.tick_labels.font.size = Pt(11)
    ch.value_axis.tick_labels.font.name = ch.category_axis.tick_labels.font.name = FONT
    ch.value_axis.tick_labels.number_format, ch.value_axis.tick_labels.number_format_is_linked = '$#,##0;-$#,##0', False
    ch.value_axis.format.line.fill.background()
    ch.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW

    heads = ["Strategy", "Targeted", "Cost", "Value saved", "ROI"]
    tbl = s.shapes.add_table(len(st) + 1, 5, Inches(7.5), Inches(1.9), Inches(5.2), Inches(3.4)).table
    for j, (h, w) in enumerate(zip(heads, [1.8, 0.9, 0.85, 0.95, 0.7])):
        tbl.columns[j].width = Inches(w)
        cell(tbl.cell(0, j), h, 12, True, INK, LIGHT, PP_ALIGN.LEFT if j == 0 else PP_ALIGN.RIGHT)
    for i, (nm, x) in enumerate(zip(names, st), start=1):
        hi = x["strategy"].startswith("Value-based (gain")
        vals = [nm.replace("\n", " "), f"{x['customers_targeted']:,}", usd(x["cost_usd"]), usd(x["value_saved_usd"]),
                "n/a" if x["cost_usd"] == 0 else pct(x["roi"])]
        for j, v in enumerate(vals):
            cell(tbl.cell(i, j), v, 12, hi, INK, WHITE, PP_ALIGN.LEFT if j == 0 else PP_ALIGN.RIGHT)
    text(s, 7.5, 5.55, 5.2, 1.2,
         "Ranking by expected gain, not churn risk, is what turns a loss into a profit: the riskiest 10% "
         "includes many customers worth less than the offer.", size=14)
    footer(s, f"USD. Save rate {pct(R['targeting']['assumptions']['save_rate'])} and offer cost "
              f"{usd(R['targeting']['assumptions']['offer_cost'])} per targeted customer are assumptions. "
              "Value saved = churn probability x save rate x CLV.")
    s.notes_slide.notes_text_frame.text = (
        "Budget version: with a fixed budget, fund the highest expected-gain customers first; ROI rises because "
        "only the best part of the list is funded.")


def slide4(prs, R):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    be = R["stress"]["break_even_save_rate"]
    sc = R["stress"]["scenarios"]
    title(s, f"The case holds if the offer saves more than {pct(be['value_based_list_base'], 1)} of would-be churners; "
             f"it loses money in {R['stress']['scenarios_total'] - R['stress']['scenarios_fixed_list_positive']} of "
             f"{R['stress']['scenarios_total']} stress scenarios")
    tbl = s.shapes.add_table(len(sc) + 1, 5, Inches(0.6), Inches(1.9), Inches(6.6), Inches(4.8)).table
    for j, (h, w) in enumerate(zip(["Save rate", "Offer cost", "Margin", "Net return", "ROI"], [1.2, 1.3, 1.4, 1.5, 1.2])):
        tbl.columns[j].width = Inches(w)
        cell(tbl.cell(0, j), h, 12, True, INK, LIGHT, PP_ALIGN.RIGHT)
    for i, x in enumerate(sc, start=1):
        neg = x["fixed_list_net_usd"] < 0
        a = R["targeting"]["assumptions"]
        base = x["save_rate"] == a["save_rate"] and x["offer_cost_usd"] == a["offer_cost"] and x["margin_multiplier"] == 1
        vals = [pct(x["save_rate"]), f"${x['offer_cost_usd']:.2f}", "base" if x["margin_multiplier"] == 1 else "-20%",
                usd(x["fixed_list_net_usd"]), pct(x["fixed_list_roi"])]
        for j, v in enumerate(vals):
            cell(tbl.cell(i, j), v, 12, base, RED if (neg and j >= 3) else INK, LIGHT if base else WHITE, PP_ALIGN.RIGHT)
        tbl.rows[i].height = Inches(0.33)
    text(s, 7.6, 1.9, 5.1, 4.8, [
        [("Risks", {"size": 20, "bold": True, "color": NAVY})],
        [("Save rate is assumed, not measured. ", {"bold": True}),
         (f"Below {pct(be['value_based_list_base'], 1)} the list loses money ({pct(be['value_based_list_cost_x1.5'], 1)} if offers cost 50% more). "
          f"A blanket offer would need {pct(be['blanket_base'], 0)}.", {})],
        [("Model is optimistic on this list. ", {"bold": True}),
         (f"On actual churn outcomes the break-even rises to {pct(be['value_based_list_actual_labels'], 1)}: picking the highest "
          "predicted value also picks some over-predicted risk.", {})],
        [("Snapshot data. ", {"bold": True}),
         ("No dates, so features and churn overlap in time. We used the model without recent-spend features, but a "
          "live test is the only real proof.", {})],
    ], size=14)
    footer(s, "Net return of the base value-based list (chosen at base assumptions) re-valued under each scenario. USD. "
              "Margin -20% = interchange and interest-margin rates cut by 20%. Base case shaded.")
    s.notes_slide.notes_text_frame.text = (
        "If we re-select the list under each scenario instead of keeping it fixed, every scenario is positive, "
        "because we simply target fewer customers. See outputs/tables/stress_test.csv.")


def slide5(prs, R):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    h = R["holdout"]["by_save_rate"]
    n20, n10 = h["save_rate_0.20"]["n_per_arm"], h["save_rate_0.10"]["n_per_arm"]
    vb_n = next(x for x in R["targeting"]["strategies"] if x["strategy"].startswith("Value-based (gain"))["customers_targeted"]
    title(s, "Prove it with a randomised holdout before scaling the budget")
    steps = [("1  Select", "Score the book and build the value-based list each month."),
             ("2  Randomise", "Split the list at random: treatment gets the offer, control gets nothing."),
             ("3  Measure", "After 90 days compare churn: save rate = 1 - treated churn / control churn."),
             ("4  Decide", "Re-run the business case with the measured save rate; scale only if it beats break-even.")]
    for i, (hd, body) in enumerate(steps):
        x = 0.6 + i * 3.1
        box(s, x, 1.9, 2.8, 2.0, LIGHT)
        text(s, x + 0.2, 2.05, 2.4, 0.5, hd, size=18, bold=True, color=NAVY)
        text(s, x + 0.2, 2.65, 2.4, 1.5, body, size=14)
    text(s, 0.6, 4.6, 6.0, 2.2, [
        [(f"{n20:,} per arm", {"size": 36, "bold": True, "color": NAVY})],
        f"to detect a {pct(R['targeting']['assumptions']['save_rate'])} save rate (80% power, 5% significance). "
        f"One month's list here is {vb_n:,} customers, so pool several waves."], size=15)
    text(s, 6.9, 4.6, 5.8, 2.2, [
        [(f"{n10:,} per arm", {"size": 36, "bold": True, "color": GREY})],
        "to confirm a save rate near break-even (10%). The control group is the cost of knowing: "
        "it forgoes the offer, so keep it as small as the test allows."], size=15)
    footer(s, f"Sample sizes: two-proportion test, expected untreated churn of the list "
              f"{pct(h['save_rate_0.20']['control_churn'], 1)} from the model (src/holdout.py).")
    s.notes_slide.notes_text_frame.text = (
        "This also gives uplift data: with treatment and control we can later model who responds to the offer, "
        "not only who is likely to churn.")


def main():
    R = load_results()
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    for f in (slide1, slide2, slide3, slide4, slide5):
        f(prs, R)
    prs.save(OUT / "cxo_summary.pptx")
    print("wrote", OUT / "cxo_summary.pptx")


if __name__ == "__main__":
    main()
