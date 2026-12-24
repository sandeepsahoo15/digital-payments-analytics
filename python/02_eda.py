"""
02_eda.py
Exploratory data analysis on the cleaned data:
  missing values -> outliers -> distributions -> trends -> categories -> geography
  -> payment methods & success rate -> time-of-day / weekday patterns
Charts go to images/, summary tables to outputs/eda/.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.ticker import FuncFormatter

from plot_style import BAD, INK, INK2, MUTED, PAL, crore

ROOT = Path(__file__).resolve().parents[1]
PROC, IMG, OUT = ROOT / "data" / "processed", ROOT / "images", ROOT / "outputs" / "eda"
IMG.mkdir(exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)

tx = pd.read_csv(PROC / "transactions_clean.csv", parse_dates=["transaction_datetime", "transaction_date"])
cust = pd.read_csv(PROC / "customers_clean.csv")
ok = tx[tx.is_success == 1]

# ---------- 1. Shape, types, missing values ----------
print(f"Transactions: {len(tx):,} rows x {tx.shape[1]} columns | customers: {len(cust):,}")
print(f"Date range: {tx.transaction_date.min().date()} to {tx.transaction_date.max().date()}")
miss = tx.isna().mean().mul(100).round(2).rename("pct_missing").to_frame()
miss["note"] = np.where(miss.index == "failure_reason", "blank for successful payments (expected)",
                np.where(miss.index == "upi_bank", "blank for non-UPI payments (expected)", ""))
miss.to_csv(OUT / "missing_values.csv")
print(miss[miss.pct_missing > 0])

# ---------- 2. Outliers and distribution of amount ----------
desc = ok.amount.describe(percentiles=[0.25, 0.5, 0.75, 0.9, 0.99]).round(0)
desc.to_csv(OUT / "amount_summary.csv")
print("\nAmount summary (successful):\n", desc)
print(f"Skew: {ok.amount.skew():.2f} -> heavily right-skewed; analyse on log scale")
fig, ax = plt.subplots(1, 2, figsize=(11, 3.6))
ax[0].hist(ok.amount.clip(upper=ok.amount.quantile(0.99)), bins=60, color=PAL[0])
ax[0].set_title("Transaction amount (₹, capped at 99th pct)"); ax[0].set_ylabel("Transactions")
ax[1].hist(np.log10(ok.amount), bins=60, color=PAL[0])
ax[1].set_xticks([1, 2, 3, 4, 5], ["₹10", "₹100", "₹1K", "₹10K", "₹1L"])
ax[1].set_title("Same data on a log scale: roughly log-normal")
fig.tight_layout(); fig.savefig(IMG / "eda_amount_distribution.png"); plt.close(fig)

fig, ax = plt.subplots(figsize=(9, 4))
order = ok.groupby("merchant_category").amount.median().sort_values().index
sns.boxplot(data=ok, y="merchant_category", x="amount", order=order, color=PAL[0], showfliers=False,
            linewidth=0.8, ax=ax)
ax.set_xscale("log"); ax.set_xlabel("Amount (₹, log scale; whiskers 1.5×IQR, outliers hidden)"); ax.set_ylabel("")
ax.set_title("Ticket size by category")
fig.tight_layout(); fig.savefig(IMG / "eda_amount_by_category.png"); plt.close(fig)

# ---------- 3. Monthly trends ----------
m = tx.groupby("txn_month").agg(attempts=("transaction_id", "count"), successes=("is_success", "sum"))
m["active"] = ok.groupby("txn_month").customer_id.nunique()   # active = at least one successful payment, as in the SQL
m["tpv"] = ok.groupby("txn_month").amount.sum()
m["success_rate"] = m.successes / m.attempts * 100
m.round(2).to_csv(OUT / "monthly_trend.csv")
fig, ax = plt.subplots(1, 2, figsize=(11, 3.6))
ax[0].bar(m.index, m.successes, color=PAL[0], width=0.7); ax[0].set_title("Monthly successful transactions")
ax[1].bar(m.index, m.tpv, color=PAL[0], width=0.7); ax[1].set_title("Monthly TPV (₹ crore)")
ax[1].yaxis.set_major_formatter(FuncFormatter(crore))
for a in ax:
    a.tick_params(axis="x", rotation=45)
fig.tight_layout(); fig.savefig(IMG / "eda_monthly_trend.png"); plt.close(fig)

# ---------- 4. Category and city ----------
cat = ok.groupby("merchant_category").agg(txns=("transaction_id", "count"), tpv=("amount", "sum")).sort_values("tpv")
city = ok.groupby("city").amount.sum().sort_values().tail(15)
fig, ax = plt.subplots(1, 2, figsize=(12, 4.4))
ax[0].barh(cat.index, cat.tpv, color=PAL[0], height=0.65); ax[0].xaxis.set_major_formatter(FuncFormatter(crore))
ax[0].set_title("TPV by merchant category")
tier = cust.set_index("city").city_tier.groupby(level=0).first()
colors = [PAL[0] if tier[c] == "Tier 1" else PAL[1] if tier[c] == "Tier 2" else PAL[2] for c in city.index]
ax[1].barh(city.index, city.values, color=colors, height=0.65); ax[1].xaxis.set_major_formatter(FuncFormatter(crore))
ax[1].set_title("TPV by city (top 15)")
from matplotlib.patches import Patch
ax[1].legend(handles=[Patch(color=PAL[i], label=f"Tier {i+1}") for i in range(3)], frameon=False, loc="lower right")
fig.tight_layout(); fig.savefig(IMG / "eda_category_city.png"); plt.close(fig)

# ---------- 5. Payment method and success rate ----------
pm = tx.groupby("payment_method").agg(attempts=("transaction_id", "count"), success=("is_success", "mean")).sort_values("attempts")
mm = tx.groupby("txn_month").is_success.mean() * 100
fig, ax = plt.subplots(1, 2, figsize=(11, 3.6))
ax[0].barh(pm.index, pm.attempts, color=PAL[0], height=0.6)
for i, (a, s) in enumerate(zip(pm.attempts, pm.success)):
    ax[0].text(a, i, f"  {s:.1%} success", va="center", fontsize=9, color=INK)
ax[0].set_xlim(0, pm.attempts.max() * 1.35); ax[0].set_title("Attempts and success rate by payment method")
ax[1].plot(mm.index, mm.values, color=PAL[0], lw=2, marker="o", ms=4)
ax[1].set_ylim(90, 100); ax[1].tick_params(axis="x", rotation=45); ax[1].set_title("Payment success rate by month (%)")
ax[1].annotate("Aug dip: partner-bank outage", xy=(8, mm.iloc[8]), xytext=(1.5, 92), fontsize=9,
               arrowprops=dict(arrowstyle="-", color=INK2))
fig.tight_layout(); fig.savefig(IMG / "eda_payment_success.png"); plt.close(fig)

# ---------- 6. Time patterns: hour x weekday heatmap ----------
hw = tx[tx.transaction_date >= "2026-06-01"].pivot_table(index="weekday", columns="txn_hour", values="transaction_id",
                                                       aggfunc="count").reindex(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
fig, ax = plt.subplots(figsize=(11, 3.4))
sns.heatmap(hw, cmap=sns.light_palette(PAL[0], as_cmap=True), cbar_kws={"label": "Attempts"}, ax=ax, linewidths=0.3, linecolor="white")
ax.set_title("When do people pay? Attempts by weekday and hour (Jun–Nov 2026)"); ax.set_xlabel("Hour of day"); ax.set_ylabel("")
fig.tight_layout(); fig.savefig(IMG / "eda_peak_heatmap.png"); plt.close(fig)

# ---------- 7. Correlation between customer-level metrics ----------
cm = ok.groupby("customer_id").agg(txns=("transaction_id", "count"), tpv=("amount", "sum"), avg_ticket=("amount", "mean"),
                                   categories=("merchant_category", "nunique"), active_months=("txn_month", "nunique"))
corr = np.log1p(cm).corr().round(2)
corr.to_csv(OUT / "customer_metric_correlations.csv")
print("\nCorrelation of customer metrics (log scale):\n", corr)
print("\nEDA charts written to images/")

# ---------- 8. One-page overview image for the README ----------
last, prev = m.index[-1], m.index[-2]
kpis = [("Total transactions", f"{len(tx):,}", "12 months"),
        ("TPV", f"₹{ok.amount.sum() / 1e7:,.1f} Cr", f"{m.tpv[last] / m.tpv[prev] - 1:+.1%} MoM (Nov)"),
        ("Avg transaction value", f"₹{ok.amount.mean():,.0f}", "successful payments"),
        ("Success rate", f"{tx.is_success.mean():.1%}", f"Aug low: {m.success_rate.min():.1f}%"),
        ("Active customers (Nov)", f"{m.active[last]:,}", f"{m.active[last] / m.active[prev] - 1:+.1%} MoM")]
fig = plt.figure(figsize=(13, 7.2))
gs = fig.add_gridspec(1, 5, top=0.86, bottom=0.74, wspace=0.25)
gb = fig.add_gridspec(2, 2, top=0.66, bottom=0.06, width_ratios=[1.45, 1], hspace=0.65, wspace=0.32)
for i, (lbl, val, sub) in enumerate(kpis):
    a = fig.add_subplot(gs[0, i]); a.axis("off")
    a.add_patch(plt.Rectangle((0, 0), 1, 1, transform=a.transAxes, color="#eef4fc", zorder=0))
    a.text(0.06, 0.78, lbl, fontsize=9, color=INK2, transform=a.transAxes, weight="bold")
    a.text(0.06, 0.36, val, fontsize=17, color="#1f3a5f", transform=a.transAxes, weight="bold")
    a.text(0.06, 0.1, sub, fontsize=8, color=INK2, transform=a.transAxes)
a1 = fig.add_subplot(gb[0, 0]); a1.bar(m.index, m.tpv, color=PAL[0], width=0.7)
a1.yaxis.set_major_formatter(FuncFormatter(crore)); a1.set_title("Monthly TPV"); a1.tick_params(axis="x", rotation=45, labelsize=8)
a2 = fig.add_subplot(gb[:, 1]); a2.barh(cat.index, cat.tpv, color=PAL[0], height=0.65)
a2.xaxis.set_major_formatter(FuncFormatter(crore)); a2.set_title("TPV by category")
a3 = fig.add_subplot(gb[1, 0]); a3.plot(mm.index, mm.values, color=PAL[0], lw=2, marker="o", ms=3)
a3.set_ylim(90, 100); a3.set_title("Payment success rate (%)"); a3.tick_params(axis="x", rotation=45, labelsize=8)
fig.suptitle("Digital Payments: Executive Overview (Dec 2025 – Nov 2026)", x=0.125, y=0.95, ha="left", fontsize=14, weight="bold", color=INK)
fig.savefig(IMG / "overview.png", bbox_inches=None); plt.close(fig)
print("overview.png written")
