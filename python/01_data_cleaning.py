"""
01_data_cleaning.py
Raw -> processed. Every fix is logged to outputs/data_quality_report.csv so a reviewer can see
exactly what changed and why.

Checks and fixes
  1. Exact duplicate transactions (same transaction_id)       -> drop
  2. Negative amounts (sign error in the export)              -> take absolute value
  3. Impossible amounts (> Rs 2,00,000, above app limits)      -> drop as invalid
  4. Inconsistent labels ('upi', 'UPI ', 'SUCCESS')           -> standardise
  5. Missing device_type                                      -> 'Unknown'
  6. Missing customer age_group                               -> 'Unknown'
  7. Statistical outliers (IQR on log amount)                 -> FLAG only, keep (real big purchases)
Derived columns for analysis: date, month, hour, weekday, customer_type (New/Returning),
is_success, merchant_fee (assumed revenue).
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, PROC, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed", ROOT / "outputs"
PROC.mkdir(parents=True, exist_ok=True); OUT.mkdir(exist_ok=True)

tx = pd.read_csv(RAW / "transactions.csv.gz", parse_dates=["transaction_datetime"])
cust = pd.read_csv(RAW / "customers.csv")
mer = pd.read_csv(RAW / "merchants.csv")
log = []
def note(table, check, rows, action):
    log.append({"table": table, "check": check, "rows_affected": int(rows), "action": action})
    print(f"{table:13s} {check:45s} {rows:>7,}  -> {action}")

print(f"Raw transactions: {len(tx):,}")
# failure_reason is blank for successful payments and upi_bank for non-UPI payments: structural, not missing
miss = tx.drop(columns=["failure_reason", "upi_bank"]).isna().sum()
note("transactions", "Missing values (excl. structural blanks)", miss.sum(),
     "; ".join(f"{k}={v}" for k, v in miss.items() if v) or "none")

n = len(tx); tx = tx.drop_duplicates("transaction_id")
note("transactions", "Duplicate transaction_id", n - len(tx), "dropped")

neg = tx.amount < 0
note("transactions", "Negative amount (sign error)", neg.sum(), "absolute value taken")
tx["amount"] = tx.amount.abs()

bad = tx.amount > 200000
note("transactions", "Amount above Rs 2,00,000 limit", bad.sum(), "dropped as invalid")
tx = tx[~bad]

for col, valid in [("payment_method", ["UPI", "Card", "Wallet", "BNPL"]), ("transaction_status", ["Success", "Failed"])]:
    before = tx[col].copy()
    tx[col] = tx[col].str.strip().str.lower().map({v.lower(): v for v in valid})
    note("transactions", f"Inconsistent {col} labels", (before != tx[col]).sum(), f"standardised to {valid}")
    assert tx[col].notna().all(), f"unmapped {col} values"

note("transactions", "Missing device_type", tx.device_type.isna().sum(), "filled 'Unknown'")
tx["device_type"] = tx.device_type.fillna("Unknown")

note("customers", "Missing age_group", cust.age_group.isna().sum(), "filled 'Unknown'")
cust["age_group"] = cust.age_group.fillna("Unknown")

la = np.log(tx.amount)
q1, q3 = la.quantile([0.25, 0.75]); iqr = q3 - q1
tx["is_amount_outlier"] = ((la < q1 - 1.5 * iqr) | (la > q3 + 1.5 * iqr)).astype(int)
note("transactions", "Statistical outliers (IQR on log amount)", tx.is_amount_outlier.sum(), "flagged, kept (valid large purchases)")

# ---- Derived fields ----
tx = tx.sort_values("transaction_datetime").reset_index(drop=True)
tx["transaction_date"] = tx.transaction_datetime.dt.date
tx["txn_month"] = tx.transaction_datetime.dt.strftime("%Y-%m")
tx["txn_hour"] = tx.transaction_datetime.dt.hour
tx["weekday"] = tx.transaction_datetime.dt.day_name().str[:3]
first_month = tx.groupby("customer_id").txn_month.transform("min")
tx["customer_type"] = np.where(tx.txn_month == first_month, "New", "Returning")
tx["is_success"] = (tx.transaction_status == "Success").astype(int)
tx = tx.merge(mer[["merchant_id", "merchant_fee_rate"]], on="merchant_id", how="left")
tx["merchant_fee"] = (tx.amount * tx.merchant_fee_rate * tx.is_success).round(2)
tx = tx.drop(columns="merchant_fee_rate")

assert tx.transaction_id.is_unique and (tx.amount > 0).all()
cols = ["transaction_id", "customer_id", "merchant_id", "transaction_datetime", "transaction_date", "txn_month",
        "txn_hour", "weekday", "amount", "merchant_category", "city", "state", "payment_method", "device_type",
        "upi_bank", "transaction_status", "failure_reason", "is_success", "customer_type", "cashback",
        "merchant_fee", "is_amount_outlier"]
tx = tx[cols]
# "\n" line endings on every OS: MySQL LOAD DATA would otherwise keep Windows' "\r" in the last column
tx.to_csv(PROC / "transactions_clean.csv", index=False, date_format="%Y-%m-%d %H:%M:%S", lineterminator="\n")
# Compressed copy for the Power BI model (the plain CSV is too large for GitHub)
# mtime=1 leaves the run time out of the file, so Git only sees a change when the data changes
tx.to_csv(PROC / "transactions_clean.csv.gz", index=False, date_format="%Y-%m-%d %H:%M:%S", lineterminator="\n",
          compression={"method": "gzip", "mtime": 1})
cust.to_csv(PROC / "customers_clean.csv", index=False, lineterminator="\n")
mer.to_csv(PROC / "merchants_clean.csv", index=False, lineterminator="\n")
pd.DataFrame(log).to_csv(OUT / "data_quality_report.csv", index=False)
print(f"Clean transactions: {len(tx):,}  ->  data/processed/")
