"""
00_generate_data.py
Generate a realistic, clearly documented SYNTHETIC dataset for an Indian digital payments app
(UPI, cards, wallet, BNPL). Real payments data is confidential, so we simulate it with known
behaviour built in, and the analysis then has to rediscover that behaviour from the data alone.

Built-in behaviour (the "ground truth" the analysis should find):
  1. Growth: organic growth plus a cashback campaign (Mar-May 2026) that spikes sign-ups,
     but campaign users churn much faster.
  2. Reliability: a partner-bank outage (Aug 2026) spikes UPI failures; customers who hit
     repeated failures churn more.
  3. Acquisition quality: referral users retain best; paid-social users worst (after cashback).
  4. Geography: Tier-2/3 cities grow faster with smaller tickets and heavier UPI use.
  5. Time patterns: lunch and evening peaks, weekend peaks, salary-day lift, month-end dip,
     festive season (Navratri-Diwali, mid-Oct to mid-Nov).
  6. Messy raw data for the cleaning step: duplicates, sign errors, impossible amounts,
     inconsistent text labels, missing values.

Outputs: data/raw/customers.csv, data/raw/merchants.csv, data/raw/transactions.csv.gz
Seeded: every run produces identical data.
"""
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

START, END = pd.Timestamp("2025-12-01"), pd.Timestamp("2026-11-30")
N_CUSTOMERS, N_MERCHANTS = 20000, 1500

# ---------------- Reference data ----------------
CATEGORIES = {  # name: (share of merchants, mean ticket INR, assumed merchant fee %)
    "Grocery": (0.22, 450, 0.0030), "Food & Dining": (0.15, 380, 0.0120),
    "Recharge & Bills": (0.14, 520, 0.0050), "Fuel": (0.08, 1100, 0.0040),
    "Fashion": (0.09, 1600, 0.0180), "Electronics": (0.05, 6500, 0.0150),
    "Travel": (0.06, 3200, 0.0160), "Entertainment": (0.07, 420, 0.0140),
    "Pharmacy": (0.06, 600, 0.0060), "P2P Transfer": (0.08, 1300, 0.0000),
}
CITIES = [  # city, state, tier, weight within tier
    ("Mumbai", "Maharashtra", "Tier 1", 0.20), ("Delhi", "Delhi", "Tier 1", 0.20),
    ("Bengaluru", "Karnataka", "Tier 1", 0.18), ("Hyderabad", "Telangana", "Tier 1", 0.12),
    ("Chennai", "Tamil Nadu", "Tier 1", 0.10), ("Pune", "Maharashtra", "Tier 1", 0.08),
    ("Kolkata", "West Bengal", "Tier 1", 0.07), ("Ahmedabad", "Gujarat", "Tier 1", 0.05),
    ("Jaipur", "Rajasthan", "Tier 2", 0.14), ("Lucknow", "Uttar Pradesh", "Tier 2", 0.14),
    ("Indore", "Madhya Pradesh", "Tier 2", 0.11), ("Bhubaneswar", "Odisha", "Tier 2", 0.10),
    ("Surat", "Gujarat", "Tier 2", 0.10), ("Patna", "Bihar", "Tier 2", 0.10),
    ("Coimbatore", "Tamil Nadu", "Tier 2", 0.09), ("Kochi", "Kerala", "Tier 2", 0.08),
    ("Nagpur", "Maharashtra", "Tier 2", 0.07), ("Chandigarh", "Chandigarh", "Tier 2", 0.07),
    ("Varanasi", "Uttar Pradesh", "Tier 3", 0.16), ("Cuttack", "Odisha", "Tier 3", 0.13),
    ("Guntur", "Andhra Pradesh", "Tier 3", 0.13), ("Gorakhpur", "Uttar Pradesh", "Tier 3", 0.12),
    ("Udaipur", "Rajasthan", "Tier 3", 0.12), ("Mysuru", "Karnataka", "Tier 3", 0.12),
    ("Siliguri", "West Bengal", "Tier 3", 0.11), ("Jalandhar", "Punjab", "Tier 3", 0.11),
]
city_df = pd.DataFrame(CITIES, columns=["city", "state", "city_tier", "w"])
METHODS = ["UPI", "Card", "Wallet", "BNPL"]
METHOD_P = {"Tier 1": [0.62, 0.22, 0.10, 0.06], "Tier 2": [0.74, 0.12, 0.10, 0.04], "Tier 3": [0.82, 0.06, 0.10, 0.02]}
IOS_P = {"Tier 1": 0.25, "Tier 2": 0.12, "Tier 3": 0.06}
BANKS, BANK_P = ["Bank A", "Bank B", "Bank C", "Bank D", "Bank E"], [0.30, 0.25, 0.20, 0.15, 0.10]
FAIL_REASONS = ["Insufficient balance", "Incorrect PIN", "Bank server down", "Timeout", "Limit exceeded"]
FAIL_P = [0.35, 0.25, 0.15, 0.15, 0.10]
HOUR_W = np.array([0.3, 0.15, 0.1, 0.08, 0.1, 0.3, 0.8, 1.4, 2.2, 2.8, 3.2, 3.6,
                   4.6, 4.8, 3.9, 3.4, 3.5, 4.0, 4.8, 5.8, 6.4, 5.9, 4.2, 1.8])
HOUR_P = HOUR_W / HOUR_W.sum()

# ---------------- Merchants ----------------
cat_names = list(CATEGORIES)
cat_p = np.array([CATEGORIES[c][0] for c in cat_names]); cat_p /= cat_p.sum()
merchants = pd.DataFrame({"merchant_id": [f"M{i:05d}" for i in range(1, N_MERCHANTS + 1)],
                          "merchant_category": rng.choice(cat_names, N_MERCHANTS, p=cat_p)})
merchants["merchant_fee_rate"] = merchants.merchant_category.map(lambda c: CATEGORIES[c][2])
merch_by_cat = merchants.groupby("merchant_category").merchant_id.apply(np.array).to_dict()

# ---------------- Customers ----------------
days = pd.date_range(START, END, freq="D")
w = np.linspace(1.0, 1.6, len(days))
campaign_days = (days >= "2026-03-01") & (days <= "2026-05-31")
w[campaign_days] *= 2.2
signup = pd.DatetimeIndex(rng.choice(days, N_CUSTOMERS, p=w / w.sum())).sort_values()
in_campaign = signup.isin(days[campaign_days])
channel = np.where(in_campaign & (rng.random(N_CUSTOMERS) < 0.55), "Cashback Campaign",
                   rng.choice(["Organic", "Referral", "Paid Social", "Search Ads"], N_CUSTOMERS, p=[0.38, 0.24, 0.22, 0.16]))
frac = (signup - START).days / (END - START).days
tier = np.array([rng.choice(["Tier 1", "Tier 2", "Tier 3"], p=[0.55 - 0.15 * f, 0.30 + 0.08 * f, 0.15 + 0.07 * f]) for f in frac])
city = np.empty(N_CUSTOMERS, dtype=object)
for t in ["Tier 1", "Tier 2", "Tier 3"]:
    sub = city_df[city_df.city_tier == t]
    idx = np.where(tier == t)[0]
    city[idx] = rng.choice(sub.city.values, len(idx), p=(sub.w / sub.w.sum()).values)
device = np.array([rng.choice(["Android", "iOS", "Web"], p=[0.95 - IOS_P[t], IOS_P[t], 0.05]) for t in tier])
customers = pd.DataFrame({
    "customer_id": [f"C{i:06d}" for i in range(1, N_CUSTOMERS + 1)],
    "signup_date": signup.date, "acquisition_channel": channel,
    "age_group": rng.choice(["18-24", "25-34", "35-44", "45-54", "55+"], N_CUSTOMERS, p=[0.24, 0.38, 0.21, 0.11, 0.06]),
    "kyc_status": rng.choice(["Full KYC", "Min KYC"], N_CUSTOMERS, p=[0.68, 0.32]),
    "city": city, "primary_device": device,
})
customers = customers.merge(city_df[["city", "state", "city_tier"]], on="city", how="left")
customers = customers.sort_values("customer_id").reset_index(drop=True)

# ---------------- Calendar seasonality ----------------
cal = pd.date_range(START, END, freq="D")
dw = np.ones(len(cal))
dw[cal.dayofweek == 5] *= 1.25; dw[cal.dayofweek == 6] *= 1.30; dw[cal.dayofweek == 0] *= 0.90
dw[cal.day <= 5] *= 1.20; dw[cal.day >= 26] *= 0.88
dw[(cal >= "2026-10-15") & (cal <= "2026-11-12")] *= 1.30
DAY_W = pd.Series(dw, index=cal)

# ---------------- Transactions (customer-month simulation) ----------------
RET = {"Organic": 0.93, "Referral": 0.95, "Paid Social": 0.88, "Search Ads": 0.90, "Cashback Campaign": 0.80}
FREQ = {"Organic": 9, "Referral": 10, "Paid Social": 7, "Search Ads": 8, "Cashback Campaign": 7}
TICKET = {"Tier 1": 1.25, "Tier 2": 0.9, "Tier 3": 0.7}
MEAN_TICKET = np.array([CATEGORIES[c][1] for c in cat_names])
outage = (pd.Timestamp("2026-08-04"), pd.Timestamp("2026-08-24 23:59:59"))
months = pd.date_range(START, END, freq="MS")
chunks = []
for c in customers.itertuples(index=False):
    sd = pd.Timestamp(c.signup_date)
    p_stay = RET[c.acquisition_channel] + (0.02 if c.kyc_status == "Full KYC" else -0.03)
    freq = FREQ[c.acquisition_channel] * rng.lognormal(0, 0.5)
    bank = rng.choice(BANKS, p=BANK_P)
    pref = rng.choice(len(cat_names), 3, replace=False, p=cat_p)
    for m in months:
        m_end = m + pd.offsets.MonthEnd(0)
        if m_end < sd:
            continue
        lo = max(m, sd)
        wts = DAY_W[lo:m_end].to_numpy()
        n = rng.poisson(freq * len(wts) / 30 * wts.mean())
        fails = 0
        if n:
            day_off = rng.choice(len(wts), n, p=wts / wts.sum())
            ts = (lo + pd.to_timedelta(day_off, "D") + pd.to_timedelta(rng.choice(24, n, p=HOUR_P), "h")
                  + pd.to_timedelta(rng.integers(0, 3600, n), "s"))
            cat = np.where(rng.random(n) < 0.7, rng.choice(pref, n), rng.choice(len(cat_names), n, p=cat_p))
            amt = np.round(MEAN_TICKET[cat] * TICKET[c.city_tier] * rng.lognormal(-0.15, 0.55, n), 2)
            meth = rng.choice(METHODS, n, p=METHOD_P[c.city_tier])
            dev = np.where(rng.random(n) < 0.9, c.primary_device, rng.choice(["Android", "iOS", "Web"], n))
            p_fail = np.where(meth == "Card", 0.05, 0.035) + np.where(dev == "Web", 0.01, 0)
            in_out = (meth == "UPI") & (bank == "Bank C") & (ts >= outage[0]) & (ts <= outage[1])
            p_fail = np.where(in_out, 0.32, p_fail)
            failed = rng.random(n) < p_fail
            fails = int(failed.sum())
            reason = np.where(in_out, np.where(rng.random(n) < 0.8, "Bank server down", "Timeout"),
                              rng.choice(FAIL_REASONS, n, p=FAIL_P))
            reason = np.where(failed, reason, None)
            cb_window = (c.acquisition_channel == "Cashback Campaign") & (ts >= "2026-03-01") & (ts <= "2026-06-15")
            cb = np.where(~failed & cb_window, np.minimum(amt * 0.10, 100),
                          np.where(~failed & (rng.random(n) < 0.05), np.minimum(amt * 0.02, 25), 0.0)).round(2)
            mer = np.array([rng.choice(merch_by_cat[cat_names[k]]) for k in cat])
        # Churn decision for this month: worse odds after failures and after cashback ends.
        p = p_stay - 0.06 * min(fails, 4)
        if c.acquisition_channel == "Cashback Campaign" and m >= pd.Timestamp("2026-06-01"):
            p -= 0.10
        churned = rng.random() > p
        if n:
            # A churning customer stops at a random point in the month, not at month-end
            # (after their last failed payment, if any: the failure is what pushed them away)
            start = ts[failed].max() if (churned and fails) else lo
            keep = ts <= start + (m_end + pd.Timedelta(days=1) - start) * rng.random() if churned else np.ones(n, bool)
            chunks.append(pd.DataFrame({
                "customer_id": c.customer_id, "merchant_id": mer, "transaction_datetime": ts,
                "amount": amt, "merchant_category": np.array(cat_names)[cat], "city": c.city, "state": c.state,
                "payment_method": meth, "device_type": dev, "upi_bank": np.where(meth == "UPI", bank, None),
                "transaction_status": np.where(failed, "Failed", "Success"), "failure_reason": reason,
                "cashback": cb})[keep])
        if churned:
            break

tx = pd.concat(chunks, ignore_index=True).sort_values("transaction_datetime").reset_index(drop=True)
tx.insert(0, "transaction_id", [f"TX{i:08d}" for i in range(1, len(tx) + 1)])

# ---------------- Inject realistic data-quality issues (raw layer only) ----------------
dups = tx.iloc[rng.choice(len(tx), 150, replace=False)]
tx = pd.concat([tx, dups], ignore_index=True)                                    # duplicate rows
i = rng.choice(len(tx), 40, replace=False); tx.loc[i, "amount"] *= -1             # sign errors
i = rng.choice(len(tx), 25, replace=False); tx.loc[i, "amount"] *= 1000           # impossible amounts
i = rng.choice(len(tx), 3000, replace=False)
tx.loc[i, "payment_method"] = tx.loc[i, "payment_method"].map(lambda s: rng.choice([s.lower(), s + " ", s.upper()]))
i = rng.choice(len(tx), 2000, replace=False)
tx.loc[i, "transaction_status"] = tx.loc[i, "transaction_status"].str.upper()     # SUCCESS / FAILED
i = rng.choice(len(tx), 800, replace=False); tx.loc[i, "device_type"] = None      # missing device
tx = tx.sample(frac=1, random_state=7).reset_index(drop=True)                     # unsorted, as exported
cust = customers.copy()
cust.loc[rng.choice(len(cust), 60, replace=False), "age_group"] = None

tx["transaction_datetime"] = tx.transaction_datetime.dt.strftime("%Y-%m-%d %H:%M:%S")
cust.to_csv(RAW / "customers.csv", index=False)
merchants.to_csv(RAW / "merchants.csv", index=False)
tx.to_csv(RAW / "transactions.csv.gz", index=False, compression="gzip")  # ~20 MB, fits GitHub
print(f"customers={len(cust):,}  merchants={len(merchants):,}  transactions={len(tx):,}")
