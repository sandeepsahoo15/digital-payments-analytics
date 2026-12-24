"""
05_build_excel_dashboard.py
Excel version of the KPI dashboard, for stakeholders without Power BI:
  * Month drop-down drives KPI tiles (INDEX/MATCH) with month-over-month change
  * Category and city tables built with SUMIFS on a pivot-ready monthly summary sheet
  * A reconciliation check, native Excel charts, and the key analysis tables
Output: dashboard/payments_kpi_dashboard.xlsx
"""
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
PROC, OUT = ROOT / "data" / "processed", ROOT / "outputs"
tx = pd.read_csv(PROC / "transactions_clean.csv", usecols=["transaction_date", "txn_month", "customer_id", "amount",
                 "merchant_category", "city", "payment_method", "is_success", "merchant_fee", "cashback"])
tx["tpv"] = tx.amount * tx.is_success

NAVY, BLUE, LIGHT, GREY = "1F3A5F", "257DE0", "EEF4FC", "666666"
HF, HFILL = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=NAVY)
BOX = Border(*(Side(style="thin", color="D9D9D9"),) * 4)

def table(ws, df, r0=1, fmt=None):
    for j, col in enumerate(df.columns, 1):
        c = ws.cell(r0, j, col); c.font, c.fill = HF, HFILL
        c.alignment = Alignment(horizontal="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(j)].width = max(12, min(32, len(str(col)) + 4))
    for i, row in enumerate(df.itertuples(index=False), r0 + 1):
        for j, v in enumerate(row, 1):
            c = ws.cell(i, j, None if pd.isna(v) else (v.item() if hasattr(v, "item") else v))
            if fmt and df.columns[j - 1] in fmt:
                c.number_format = fmt[df.columns[j - 1]]
    ws.freeze_panes = ws.cell(r0 + 1, 1)

wb = Workbook()
dash = wb.active; dash.title = "Dashboard"

# ---- Monthly KPIs (exact, so the dashboard reconciles to the rupee) ----
k = tx.groupby("txn_month").agg(attempts=("amount", "size"), successful_txns=("is_success", "sum"), tpv_inr=("tpv", "sum"),
                                fee_revenue_inr=("merchant_fee", "sum"), cashback_inr=("cashback", "sum")).reset_index()
k["active_customers"] = tx[tx.is_success == 1].groupby("txn_month").customer_id.nunique().values
k = k.round(0)
wk = wb.create_sheet("Monthly_KPIs")
table(wk, k, fmt={c: "#,##0" for c in k.columns[1:]})
n = len(k)
for col, (name, f, nf) in {"H": ("success_rate", "=C{r}/B{r}", "0.00%"), "I": ("avg_txn_value_inr", "=D{r}/C{r}", "#,##0"),
                           "J": ("net_revenue_inr", "=E{r}-F{r}", "#,##0"), "K": ("txns_per_customer", "=C{r}/G{r}", "0.0")}.items():
    wk[f"{col}1"] = name; wk[f"{col}1"].font, wk[f"{col}1"].fill = HF, HFILL; wk.column_dimensions[col].width = 18
    for r in range(2, n + 2):
        wk[f"{col}{r}"] = f.format(r=r); wk[f"{col}{r}"].number_format = nf

# ---- Pivot-ready daily summary ----
d = tx.groupby(["txn_month", "merchant_category", "city", "payment_method"]).agg(
    attempts=("amount", "size"), successes=("is_success", "sum"), tpv_inr=("tpv", "sum"),
    fee_revenue_inr=("merchant_fee", "sum")).reset_index().round(0)
wd = wb.create_sheet("Monthly_Summary")
table(wd, d, fmt={"tpv_inr": "#,##0", "fee_revenue_inr": "#,##0"})
wd.auto_filter.ref = wd.dimensions
DL = len(d) + 1
R = lambda col: f"Monthly_Summary!${col}$2:${col}${DL}"  # A month, B category, C city, E attempts, F successes, G tpv, H fee

# ---- Dashboard ----
dash.sheet_view.showGridLines = False
dash.column_dimensions["A"].width = 2
for c in "BCDEFGHIJK":
    dash.column_dimensions[c].width = 15
dash["B2"] = "Digital Payments Performance Dashboard"; dash["B2"].font = Font(size=18, bold=True, color=NAVY)
dash["B3"] = "Select month ▸"; dash["B3"].font = Font(bold=True, color=GREY)
dash["C3"] = k.txn_month.iloc[-1]
dash["C3"].fill, dash["C3"].font, dash["C3"].border = PatternFill("solid", fgColor="FFF2CC"), Font(bold=True, size=12), BOX
dv = DataValidation(type="list", formula1=f"=Monthly_KPIs!$A$2:$A${n + 1}"); dash.add_data_validation(dv); dv.add("C3")
dash["E3"] = "Pick a month in the yellow cell; everything below recalculates."; dash["E3"].font = Font(italic=True, color=GREY)

M = f"MATCH($C$3,Monthly_KPIs!$A$2:$A${n + 1},0)"
cur = lambda col: f"INDEX(Monthly_KPIs!${col}$2:${col}${n + 1},{M})"
prev = lambda col: f"INDEX(Monthly_KPIs!${col}$2:${col}${n + 1},{M}-1)"
tiles = [("Total transactions", "C", "#,##0"), ("TPV (₹)", "D", "#,##0"), ("Avg transaction value (₹)", "I", "#,##0"),
         ("Success rate", "H", "0.00%"), ("Active customers", "G", "#,##0"), ("Net revenue (₹)", "J", "#,##0")]
for i, (label, col, nf) in enumerate(tiles):
    c0, r0 = 2 + (i % 3) * 3, 5 + (i // 3) * 4
    L = get_column_letter(c0)
    for rr in range(r0, r0 + 3):
        dash.merge_cells(start_row=rr, start_column=c0, end_row=rr, end_column=c0 + 2)
        for cc in range(c0, c0 + 3):
            dash.cell(rr, cc).fill = PatternFill("solid", fgColor=LIGHT)
        dash[f"{L}{rr}"].alignment = Alignment(horizontal="left", indent=1)
    dash[f"{L}{r0}"] = label; dash[f"{L}{r0}"].font = Font(color=GREY, bold=True)
    dash[f"{L}{r0 + 1}"] = f"={cur(col)}"; dash[f"{L}{r0 + 1}"].number_format = nf
    dash[f"{L}{r0 + 1}"].font = Font(size=20, bold=True, color=NAVY)
    delta = (f'TEXT(({cur(col)}-{prev(col)})*10000,"+0;-0")&" bps vs prior month"' if col == "H"
             else f'TEXT({cur(col)}/{prev(col)}-1,"+0.0%;-0.0%")&" vs prior month"')
    dash[f"{L}{r0 + 2}"] = f'=IFERROR({delta},"First month")'; dash[f"{L}{r0 + 2}"].font = Font(color=GREY, italic=True)

def month_table(r0, title, key_col, keys, label, share_label="TPV share"):
    dash[f"B{r0}"] = title; dash[f"B{r0}"].font = Font(bold=True, size=12, color=NAVY)
    for j, h in enumerate([label, "TPV (₹)", "Transactions", "Success rate", "Fee revenue (₹)", share_label]):
        c = dash.cell(r0 + 1, 2 + j, h); c.font, c.fill = HF, HFILL
    first, last = r0 + 2, r0 + 1 + len(keys)
    for i, key in enumerate(keys):
        r = first + i
        crit = f'{R("A")},$C$3,{R(key_col)},$B{r}'
        dash[f"B{r}"] = key
        dash[f"C{r}"] = f"=SUMIFS({R('G')},{crit})"
        dash[f"D{r}"] = f"=SUMIFS({R('F')},{crit})"
        dash[f"E{r}"] = f"=IFERROR(D{r}/SUMIFS({R('E')},{crit}),0)"
        dash[f"F{r}"] = f"=SUMIFS({R('H')},{crit})"
        dash[f"G{r}"] = f"=IFERROR(C{r}/SUM($C${first}:$C${last}),0)"
        for col, nf in zip("CDEFG", ["#,##0", "#,##0", "0.00%", "#,##0", "0.0%"]):
            dash[f"{col}{r}"].number_format = nf
        for col in "BCDEFG":
            dash[f"{col}{r}"].border = BOX
    dash.conditional_formatting.add(f"G{first}:G{last}", ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="84B9F3"))
    return first, last

cats = sorted(d.merchant_category.unique())
cf, cl = month_table(14, "Category performance (selected month)", "B", cats, "Category")
tot = cl + 1
dash[f"B{tot}"] = "Total"; dash[f"B{tot}"].font = Font(bold=True)
dash[f"C{tot}"] = f"=SUM(C{cf}:C{cl})"; dash[f"C{tot}"].number_format = "#,##0"; dash[f"C{tot}"].font = Font(bold=True)
dash[f"I{15}"] = "Check: category TPV = KPI TPV"; dash["I15"].font = Font(bold=True, color=GREY)
dash["I16"] = f'=IF(ABS(C{tot}-{cur("D")})<={len(cats)},"✔ reconciles","✘ mismatch")'
dash["I17"] = "(tolerance ₹1 per row for rounding)"; dash["I17"].font = Font(italic=True, color=GREY, size=9)

top_cities = tx[tx.is_success == 1].groupby("city").tpv.sum().sort_values(ascending=False).head(10).index.tolist()
month_table(tot + 3, "Top 10 cities (selected month)", "C", top_cities, "City", "Share of top 10")

r_chart = tot + 3 + 13
for title, col, anchor, kind in [("Monthly TPV (₹)", 4, f"B{r_chart}", "bar"), ("Monthly active customers", 7, f"H{r_chart}", "line")]:
    ch = BarChart() if kind == "bar" else LineChart()
    ch.title, ch.legend, ch.height, ch.width = title, None, 7, 16
    ch.add_data(Reference(wk, min_col=col, min_row=1, max_row=n + 1), titles_from_data=True)
    ch.set_categories(Reference(wk, min_col=1, min_row=2, max_row=n + 1))
    if kind == "bar":
        ch.series[0].graphicalProperties.solidFill = BLUE
    else:
        ch.series[0].graphicalProperties.line.solidFill = BLUE; ch.series[0].graphicalProperties.line.width = 28000
    dash.add_chart(ch, anchor)

# ---- Analysis tabs ----
def add(title, path, note, fmt=None):
    if not Path(path).exists():
        return
    ws = wb.create_sheet(title)
    ws["A1"] = note; ws["A1"].font = Font(italic=True, color=GREY)
    table(ws, pd.read_csv(path), r0=3, fmt=fmt)

S = OUT / "sql"
coh = S / "cust_05_cohort_retention.csv"
if coh.exists():
    c = pd.read_csv(coh).pivot(index="cohort", columns="month_number", values="retention_pct")
    c.columns = [f"M{x}" for x in c.columns]
    ws = wb.create_sheet("Cohort_Retention")
    ws["A1"] = "% of each first-payment cohort still paying N months later (SQL cust_05)"; ws["A1"].font = Font(italic=True, color=GREY)
    table(ws, c.reset_index(), r0=3)
    ws.conditional_formatting.add(f"B4:H{3 + len(c)}", ColorScaleRule(start_type="num", start_value=20, start_color="FFFFFF", end_type="num", end_value=95, end_color="257DE0"))
add("Segments", OUT / "segmentation" / "segment_profile.csv", "RFM + K-Means segments (medians) with recommended action")
add("Churn_Drivers", OUT / "segmentation" / "churn_odds_ratios.csv", "Logistic regression: odds ratio > 1 means more likely to churn")
add("Retention_Targets", OUT / "segmentation" / "retention_targets_top500.csv", "Top 500 active customers by value at risk = spend x churn probability",
    fmt={"monetary": "#,##0", "value_at_risk": "#,##0", "churn_prob": "0.0%"})
add("Forecast_30_60_90", OUT / "forecasting" / "forecast_horizons.csv", "Transaction volume forecast by horizon")
add("Forecast_Models", OUT / "forecasting" / "model_comparison.csv", "Hold-out test on the last 28 days (lower is better)")
add("Campaign_ROI", S / "biz_15_campaign_roi.csv", "Cashback campaign users vs other users who joined in the same months (SQL biz_15)")
add("Data_Quality", OUT / "data_quality_report.csv", "Cleaning steps applied before analysis")

dst = ROOT / "dashboard" / "payments_kpi_dashboard.xlsx"
dst.parent.mkdir(exist_ok=True)
wb.save(dst)
print(f"Excel dashboard written: {dst.relative_to(ROOT)}  ({len(d):,} summary rows)")
