"""
03_customer_segmentation.py
Customer data -> RFM -> RFM scores -> standardisation -> K-Means -> named segments
Then two regressions to explain behaviour:
  * Logistic regression: what predicts a customer churning (no payment in Oct-Nov 2026)?
  * Linear regression (OLS): what drives monthly spend?
Outputs: outputs/segmentation/*.csv, data/processed/customer_segments.csv (for Power BI),
         images/customer_segmentation.png, images/churn_drivers.png
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from matplotlib.ticker import FixedLocator, NullLocator
from sklearn.cluster import KMeans
from sklearn.metrics import roc_auc_score, silhouette_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from plot_style import INK, INK2, PAL

ROOT = Path(__file__).resolve().parents[1]
PROC, IMG, OUT = ROOT / "data" / "processed", ROOT / "images", ROOT / "outputs" / "segmentation"
OUT.mkdir(parents=True, exist_ok=True)
ASOF = pd.Timestamp("2026-11-30")

tx = pd.read_csv(PROC / "transactions_clean.csv", parse_dates=["transaction_date"])
cust = pd.read_csv(PROC / "customers_clean.csv", parse_dates=["signup_date"])
ok = tx[tx.is_success == 1]

# ================= 1. RFM =================
rfm = ok.groupby("customer_id").agg(last=("transaction_date", "max"), frequency=("transaction_id", "count"),
                                    monetary=("amount", "sum"))
rfm["recency_days"] = (ASOF - rfm.pop("last")).dt.days
# 1-5 scores (5 = best). rank(method="first") breaks ties so quintiles are equal-sized.
rfm["R"] = pd.qcut(rfm.recency_days.rank(method="first", ascending=False), 5, labels=[1, 2, 3, 4, 5]).astype(int)
rfm["F"] = pd.qcut(rfm.frequency.rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
rfm["M"] = pd.qcut(rfm.monetary.rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
rfm["RFM_score"] = rfm.R.astype(str) + rfm.F.astype(str) + rfm.M.astype(str)

# ================= 2. Standardise + K-Means =================
# Cluster on log-transformed raw values (skewed), then standardise so each feature counts equally.
X = StandardScaler().fit_transform(np.column_stack([np.log1p(rfm.recency_days), np.log1p(rfm.frequency), np.log1p(rfm.monetary)]))
scores = []
for k in range(2, 9):
    km = KMeans(k, n_init=10, random_state=0).fit(X)
    scores.append({"k": k, "inertia": km.inertia_, "silhouette": silhouette_score(X, km.labels_, sample_size=6000, random_state=0)})
scores = pd.DataFrame(scores); scores.round(4).to_csv(OUT / "k_selection.csv", index=False)
print(scores.round(3).to_string(index=False))
K = 5  # silhouette is nearly flat (0.37-0.40) for k=2-6; k=5 is chosen for actionability (splits one-time triers from lapsed regulars)
rfm["cluster"] = KMeans(K, n_init=10, random_state=0).fit_predict(X)

prof = rfm.groupby("cluster").agg(customers=("frequency", "size"), recency_days=("recency_days", "median"),
                                  frequency=("frequency", "median"), monetary=("monetary", "median"),
                                  R=("R", "mean"), F=("F", "mean"), M=("M", "mean"))
prof["tpv_share_pct"] = rfm.groupby("cluster").monetary.sum() / rfm.monetary.sum() * 100

# Name clusters by profile, in business language
names = {c: "Occasional" for c in prof[prof.frequency <= 5].index}   # tried us only a handful of times
rest = prof.drop(index=list(names))
recent = rest[rest.recency_days <= 30].sort_values("monetary", ascending=False)
lapsed = rest[rest.recency_days > 30].sort_values("monetary", ascending=False)
for i, c in enumerate(recent.index):
    names[c] = ["High-value", "Frequent", "Regular"][min(i, 2)]
for i, c in enumerate(lapsed.index):
    names[c] = ["At-risk", "Low-engagement"][min(i, 1)]
prof["segment"] = prof.index.map(names)
if prof.segment.duplicated().any():  # keep names unique if the data ever produces more of one type
    prof["segment"] = prof.segment + prof.groupby("segment").cumcount().map(lambda i: "" if i == 0 else f" {i + 1}")
rfm["segment"] = rfm.cluster.map(prof.segment)
prof = prof.round(2).sort_values("tpv_share_pct", ascending=False).set_index("segment")
prof.to_csv(OUT / "segment_profile.csv")
print("\n", prof.to_string())

ACTIONS = {
    "High-value": "Protect: priority support, premium card/BNPL offers, no blanket discounts",
    "Frequent": "Grow ticket size: cross-sell higher-value categories (travel, electronics)",
    "Occasional": "Build habit: tried us a few times; nudge bill payments and recharges to create a routine",
    "At-risk": "Win back now: personalised re-engagement, check for recent failed payments",
    "Low-engagement": "Low-cost re-activation only; do not spend cashback here",
}
prof["recommended_action"] = [ACTIONS.get(s.split(" ")[0], "") for s in prof.index]
prof.to_csv(OUT / "segment_profile.csv")

# Customer-level table for Power BI and CRM
seg = rfm.reset_index().merge(cust, on="customer_id", how="left")
seg[["customer_id", "recency_days", "frequency", "monetary", "R", "F", "M", "RFM_score", "segment",
     "acquisition_channel", "city", "state", "city_tier", "age_group", "primary_device"]].round(2) \
    .to_csv(PROC / "customer_segments.csv", index=False)

# ================= 3. Logistic regression: churn drivers =================
# Population: customers who joined before Aug 2026 and paid at least once Jun-Sep 2026.
# Churned = no successful payment in Oct-Nov 2026.
win = tx[(tx.transaction_date >= "2026-06-01") & (tx.transaction_date < "2026-10-01")]
f = win.groupby("customer_id").agg(attempts=("transaction_id", "count"), fails=("is_success", lambda s: (1 - s).sum()),
                                   avg_ticket=("amount", "mean"), cashback=("cashback", "sum"),
                                   categories=("merchant_category", "nunique"))
f = f[f.index.isin(ok[(ok.transaction_date >= "2026-06-01") & (ok.transaction_date < "2026-10-01")].customer_id)]
f = f.join(cust.set_index("customer_id"))
f = f[f.signup_date < "2026-08-01"]
f["churned"] = (~f.index.isin(ok[ok.transaction_date >= "2026-10-01"].customer_id)).astype(int)
f["log_attempts"] = np.log(f.attempts)
f["fail_rate_10pp"] = f.fails / f.attempts * 10
f["log_ticket"] = np.log(f.avg_ticket)
f["got_cashback"] = (f.cashback > 50).astype(int)
formula = ("churned ~ log_attempts + fail_rate_10pp + log_ticket + categories + got_cashback"
           " + C(acquisition_channel, Treatment('Organic')) + C(city_tier) + C(kyc_status)")
train, test = train_test_split(f, test_size=0.3, random_state=0, stratify=f.churned)
logit = smf.logit(formula, data=train).fit(disp=0)
auc = roc_auc_score(test.churned, logit.predict(test))
labels = {"log_attempts": "More payments (log)", "fail_rate_10pp": "Failure rate +10 pp", "log_ticket": "Avg ticket (log)",
          "categories": "Each extra category used", "got_cashback": "Received cashback",
          "C(kyc_status)[T.Min KYC]": "Min KYC (vs Full)", "C(city_tier)[T.Tier 2]": "Tier 2 city (vs Tier 1)",
          "C(city_tier)[T.Tier 3]": "Tier 3 city (vs Tier 1)"}
lab = lambda i: labels.get(i, i.replace("C(acquisition_channel, Treatment('Organic'))[T.", "Channel: ").replace("]", " (vs Organic)"))
odds = pd.DataFrame({"odds_ratio": np.exp(logit.params), "ci_low": np.exp(logit.conf_int()[0]),
                     "ci_high": np.exp(logit.conf_int()[1]), "p_value": logit.pvalues}).drop("Intercept").rename(index=lab).round(4)
odds.to_csv(OUT / "churn_odds_ratios.csv")
(OUT / "churn_model_summary.txt").write_text(str(logit.summary()) +
    f"\n\nn={len(f):,}  churn rate={f.churned.mean():.1%}  hold-out AUC={auc:.3f}\n")
print(f"\nChurn model: n={len(f):,}  churn={f.churned.mean():.1%}  hold-out AUC={auc:.3f}\n", odds.to_string())

# ================= 4. Linear regression: spend drivers =================
spend = ok.groupby(["customer_id", "txn_month"]).amount.sum().groupby("customer_id").mean().rename("monthly_spend").to_frame()
spend = spend.join(cust.set_index("customer_id")).join(ok.groupby("customer_id").merchant_category.nunique().rename("categories"))
ols = smf.ols("np.log(monthly_spend) ~ categories + C(city_tier) + C(age_group) + C(kyc_status)"
              " + C(acquisition_channel, Treatment('Organic')) + C(primary_device)", data=spend).fit(cov_type="HC1")
eff = pd.DataFrame({"coef": ols.params, "pct_effect_on_spend": (np.exp(ols.params) - 1) * 100, "p_value": ols.pvalues}).round(4)
eff.to_csv(OUT / "spend_drivers_ols.csv")
(OUT / "spend_ols_summary.txt").write_text(str(ols.summary()))
print(f"\nSpend OLS R2={ols.rsquared:.3f}\n", eff[eff.p_value < 0.05].round(2).to_string())

# ================= 5. Retention target list =================
f["churn_prob"] = logit.predict(f)
f = f.join(rfm[["monetary", "segment"]])
targets = f[f.churned == 0].assign(value_at_risk=lambda d: d.monetary * d.churn_prob).sort_values("value_at_risk", ascending=False).head(500)
targets[["segment", "acquisition_channel", "city", "monetary", "fails", "churn_prob", "value_at_risk"]].round(3).to_csv(OUT / "retention_targets_top500.csv")
print(f"\nTop-500 value at risk: ₹{targets.value_at_risk.sum():,.0f}")

# ================= Charts =================
p = prof.reset_index()
fig, ax = plt.subplots(1, 2, figsize=(12, 4.2), gridspec_kw={"width_ratios": [1.1, 1]})
yy = np.arange(len(p))[::-1]
ax[0].barh(yy + 0.18, p.customers / p.customers.sum() * 100, height=0.34, color=PAL[1], label="% of customers")
ax[0].barh(yy - 0.18, p.tpv_share_pct, height=0.34, color=PAL[0], label="% of TPV")
ax[0].set_yticks(yy, p.segment); ax[0].legend(frameon=False, loc="lower right")
ax[0].set_title("Segments: share of customers vs share of TPV")
seg_order = list(p.segment)
samp = rfm.sample(5000, random_state=0)
for i, s in enumerate(seg_order):
    d = samp[samp.segment == s]
    ax[1].scatter(d.recency_days, d.monetary, s=6, alpha=0.5, color=PAL[i], label=s, edgecolors="none")
ax[1].set_yscale("log"); ax[1].set_xlabel("Days since last payment"); ax[1].set_ylabel("Total spend (₹, log)")
ax[1].set_title("K-Means clusters on Recency and Monetary"); ax[1].legend(frameon=False, markerscale=3, fontsize=8)
fig.tight_layout(); fig.savefig(IMG / "customer_segmentation.png"); plt.close(fig)

o = odds.sort_values("odds_ratio")
fig, ax = plt.subplots(figsize=(8, 4.8))
ax.errorbar(o.odds_ratio, range(len(o)), xerr=[o.odds_ratio - o.ci_low, o.ci_high - o.odds_ratio],
            fmt="o", color=PAL[0], ecolor=INK2, ms=6, capsize=2)
ax.axvline(1, color=INK2, lw=0.8, ls="--"); ax.set_xscale("log")
ax.xaxis.set_major_locator(FixedLocator([0.2, 0.5, 1, 2, 5])); ax.xaxis.set_minor_locator(NullLocator())
ax.set_xticklabels(["0.2", "0.5", "1", "2", "5"])
ax.set_yticks(range(len(o)), o.index)
ax.set_xlabel("Odds ratio for churn (95% CI, log scale); right of 1 = more likely to churn")
ax.set_title(f"Churn drivers, logistic regression (hold-out AUC {auc:.2f})")
fig.tight_layout(); fig.savefig(IMG / "churn_drivers.png"); plt.close(fig)
print("charts written")
