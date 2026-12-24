# Digital Payments Analytics & Customer Intelligence

End-to-end analytics project on **753,000 digital payment transactions** using **MySQL, Python and Power BI**: KPI analysis, customer segmentation, transaction forecasting and business recommendations for a UPI-led payments app.

![Executive overview](images/overview.png)

## Overview

Digital payment apps process millions of small transactions a day. The data answers questions every payments business asks: is growth healthy, which customers matter most, why do customers leave, and how much volume should the platform be ready for?

This project builds the full pipeline:

```
Raw data → Cleaning (Python) → MySQL database → SQL analysis → EDA → Customer segmentation
        → Transaction forecasting → Power BI dashboard → Business recommendations
```

## Business Problem

A fast-growing payments app has grown TPV almost 20× in a year, but leadership does not know whether that growth will last. Specifically:

- Which KPIs are moving, and why?
- Who are the high-value customers, and which of them are at risk of leaving?
- Did the recent cashback campaign pay off?
- Do failed payments cost us customers?
- How many transactions should the platform plan for in the next 30, 60 and 90 days?

## Objectives

1. Track core KPIs: transactions, TPV, average transaction value, success rate, active customers, growth.
2. Analyse customer behaviour: frequency, spend, retention, lifetime value.
3. Segment customers with RFM analysis and K-Means clustering.
4. Forecast daily transaction volume and measure forecast accuracy.
5. Turn the analysis into specific, owner-assigned business recommendations.

## Dataset

Real payments data is confidential, so the dataset is **synthetic and clearly documented**. [`python/00_generate_data.py`](python/00_generate_data.py) simulates an Indian payments app with realistic behaviour (growth, a cashback campaign, a partner-bank outage, Tier 2/3 expansion, time-of-day, weekday, salary-day and festive-season patterns) and realistic data problems for the cleaning step. The analysis had to rediscover these patterns from the data alone. The generator is seeded, so every run produces identical data.

| Table | Rows | Columns |
|---|---:|---|
| `transactions` | 753,170 (clean) | transaction_id, customer_id, merchant_id, date/time, amount, merchant_category, city, state, payment_method, device_type, upi_bank, transaction_status, failure_reason, customer_type (New/Returning), cashback, merchant_fee |
| `customers` | 20,000 | signup_date, acquisition_channel, age_group, kyc_status, city, state, city_tier, primary_device |
| `merchants` | 1,500 | merchant_category, merchant_fee_rate |

**Dimensions:** 12 months · 26 cities in 16 states (Tier 1/2/3) · 10 merchant categories · 4 payment methods (UPI, Card, Wallet, BNPL) · 3 devices · 5 partner banks · 5 acquisition channels · 5 age groups.

**Cleaning** ([`python/01_data_cleaning.py`](python/01_data_cleaning.py), log in [`outputs/data_quality_report.csv`](outputs/data_quality_report.csv)): removed 150 duplicate transactions and 23 impossible amounts (above ₹2 lakh), fixed 40 sign errors, standardised ~4,300 inconsistent labels (`upi`, `UPI `, `SUCCESS`), filled 799 missing device values, and flagged (but kept) 11,596 statistical outliers that are genuine large purchases.

## Technology Stack

- **MySQL 8** (tested on MySQL 8.0 and MariaDB 10.11): schema, indexes, 30 analytical queries
- **Python**: pandas, NumPy, Matplotlib, Seaborn, scikit-learn, statsmodels
- **Power BI**: 4-page dashboard, 46 DAX measures, custom theme
- **Excel**: KPI dashboard with month selector (INDEX/MATCH, SUMIFS)
- **Jupyter**: end-to-end walkthrough notebook

## Project Architecture

```
digital-payments-analytics/
├── data/
│   ├── raw/                    generated data, as exported (with data-quality problems)
│   └── processed/              cleaned tables + segment and forecast tables for Power BI
├── sql/
│   ├── 00_schema.sql           database, tables, keys, indexes, CSV import
│   ├── 01_kpi_analysis.sql     5 queries: headline KPIs, monthly trend, MoM growth, new vs returning
│   ├── 02_customer_analysis.sql 10 queries: frequency, spend, top customers, cohorts, LTV, RFM, Pareto
│   └── 03_business_analysis.sql 15 queries: category, city, state, payment method, failures, peaks, campaign ROI
├── python/
│   ├── 00_generate_data.py
│   ├── 01_data_cleaning.py
│   ├── 02_eda.py
│   ├── 03_customer_segmentation.py
│   ├── 04_transaction_forecasting.py
│   ├── 05_build_excel_dashboard.py
│   ├── sql_runner.py           runs every SQL query and saves results to outputs/sql/
│   └── run_pipeline.py         rebuilds everything end to end
├── notebooks/analysis.ipynb    walkthrough with outputs
├── dashboard/
│   ├── payment_analytics.pbix  the 4-page Power BI report, data included
│   ├── payment_analytics_pbip/ the same report as text files
│   ├── POWER_BI_GUIDE.md       data model, refresh steps, DAX measures
│   ├── payments_theme.json     colours and fonts
│   └── payments_kpi_dashboard.xlsx  Excel dashboard
├── images/                     charts and Power BI screenshots
├── outputs/                    every query result and model output as CSV
├── INSIGHTS.md                 business memo with recommendations
├── requirements.txt
└── LICENSE
```

## SQL Analysis

30 queries in three files, each starting with the business question it answers. Techniques used: **JOINs, CTEs, subqueries (scalar, IN, derived tables), window functions (`LAG`, `RANK`, `NTILE`, running `SUM`, moving `AVG`, `PARTITION BY`), `GROUP BY`/`HAVING`, `CASE WHEN` bucketing and pivots, date arithmetic (`PERIOD_DIFF`, `DATEDIFF`).**

| File | Example questions |
|---|---|
| [`01_kpi_analysis.sql`](sql/01_kpi_analysis.sql) | Monthly transactions, TPV, ATV and success rate · MoM growth with `LAG` · cumulative TPV · month vs trailing-3-month average |
| [`02_customer_analysis.sql`](sql/02_customer_analysis.sql) | Top 20 customers and their rank within their city · repeat rate · cohort retention · lifetime value by channel · RFM scores with `NTILE` · Pareto deciles · high-value customers who are slowing down |
| [`03_business_analysis.sql`](sql/03_business_analysis.sql) | Category TPV share vs revenue share · city rank within tier · state growth · payment method reliability · failure reasons and bank-level spikes · do failures cause churn? · peak hours and days · festive lift · cashback campaign ROI |

Example: cohort retention ([`cust_05`](sql/02_customer_analysis.sql)):

```sql
WITH first_month AS (
    SELECT customer_id, MIN(txn_month) AS cohort
    FROM transactions WHERE is_success = 1
    GROUP BY customer_id
), ...
SELECT ca.cohort, cs.cohort_customers, ca.month_number,
       ROUND(100 * COUNT(DISTINCT ca.customer_id) / cs.cohort_customers, 1) AS retention_pct
FROM cohort_activity ca JOIN cohort_size cs ON cs.cohort = ca.cohort
WHERE ca.month_number BETWEEN 0 AND 6
GROUP BY ca.cohort, cs.cohort_customers, ca.month_number;
```

All query results are saved in [`outputs/sql/`](outputs/sql/).

![EDA: peak hours](images/eda_peak_heatmap.png)

## Customer Segmentation

[`python/03_customer_segmentation.py`](python/03_customer_segmentation.py)

```
Customer data → RFM (recency, frequency, monetary) → 1–5 RFM scores → log transform + standardisation
             → K-Means (k = 2–8 tested with elbow and silhouette) → 5 named segments → actions
```

The silhouette score was nearly flat for k = 2 to 6 (0.37–0.40; k = 4 scored highest at 0.40). k = 5 (0.38) was chosen because it separates "Occasional" triers from lapsed regulars, giving five groups that each need a different action.

| Segment | Customers | Share of TPV | Median days since last payment | Median payments | Action |
|---|---:|---:|---:|---:|---|
| High-value | 5,180 | 56% | 2 | 63 | Protect with service, not discounts |
| At-risk | 4,127 | 30% | 99 | 41 | Win back now, with a control group |
| Frequent | 3,656 | 7% | 2 | 16.5 | Grow ticket size with cross-sell |
| Low-engagement | 4,105 | 6% | 167 | 12 | Low-cost re-activation only |
| Occasional | 2,077 | 0.4% | 143 | 2 | Build a habit with bills and recharges |

Two regressions explain the behaviour behind the segments:

- **Logistic regression (churn)**, n = 10,291, hold-out AUC **0.83**: campaign-acquired users have 3.6× the churn odds of organic users; each +10 pp in failure rate raises churn odds 1.9×; more payments sharply lower churn.
- **Linear regression (spend)**, R² 0.48: each extra merchant category used goes with 28% higher monthly spend; Tier 3 customers spend 43% less than Tier 1.

![Customer segmentation](images/customer_segmentation.png)

## Transaction Forecasting

[`python/04_transaction_forecasting.py`](python/04_transaction_forecasting.py)

```
Daily transaction volume → STL decomposition (trend + weekly seasonality) → 3 models
→ 28-day hold-out test (MAE / RMSE / MAPE) → best model refit → 30 / 60 / 90-day forecast with 80% intervals
```

| Model | MAE | RMSE | MAPE |
|---|---:|---:|---:|
| Seasonal naive (same day last week) | 784 | 962 | 23.1% |
| Holt-Winters (damped trend + weekly season) | 1,009 | 1,137 | 32.6% |
| **Calendar regression (trend + weekday + salary days + month-end + festive)** | **156** | **176** | **4.7%** |

The simple models failed because the festive season ended inside the test window and they carried festive-level volume forward. The regression models the calendar explicitly. Forecast: **95,073 attempts in the next 30 days, 193,224 in 60, 296,007 in 90**, peaking around 3 January 2027 (80% upper bound 4,542 a day). Underlying growth is about 3% a month.

![Forecast](images/forecasting.png)

## Power BI Dashboard

The four-page report is [`dashboard/payment_analytics.pbix`](dashboard/payment_analytics.pbix). Its data is inside the file, so it opens in Power BI Desktop with nothing else to set up.

**1. Executive Overview:** KPI cards; monthly TPV, successful transactions, failure rate and net revenue; TPV by merchant category.

![Power BI: Executive Overview](images/powerbi_overview.png)

**2. Customer Intelligence:** customer and TPV share by segment; recency against spend; payment frequency; share of sign-ups still active by channel and month; top 20 customers.

![Power BI: Customer Intelligence](images/powerbi_customers.png)

**3. Transaction Analytics:** weekday × hour heatmap; failure reasons; UPI success rate by partner bank; TPV by state and payment method.

![Power BI: Transaction Analytics](images/powerbi_transactions.png)

**4. Forecasting:** daily actual volume, test prediction and forecast with the 80% interval; 30/60/90-day totals; average volume by weekday.

![Power BI: Forecasting](images/powerbi_forecast.png)

Data model, refresh steps and all 46 DAX measures: [`dashboard/POWER_BI_GUIDE.md`](dashboard/POWER_BI_GUIDE.md). The same report is also saved as text files in [`dashboard/payment_analytics_pbip/`](dashboard/payment_analytics_pbip/), so changes can be reviewed in Git. An Excel version of the KPI dashboard is in [`dashboard/payments_kpi_dashboard.xlsx`](dashboard/payments_kpi_dashboard.xlsx).

## Key Business Insights

Full memo with owners: [`INSIGHTS.md`](INSIGHTS.md).

1. **27% of customers (High-value) drive 56% of TPV.** Retention of this group matters more than acquisition.
2. **The At-risk segment holds 30% of TPV** and its typical customer has been inactive for 99 days. The top 500 by value at risk represent ₹2.7 Cr.
3. **The cashback campaign lost ₹19.3 lakh** and only 14% of its users were still active in October–November, against 54% of users who joined in the same months through other channels. Referral users are worth twice as much and 75% stay.
4. **Failed payments cause churn.** A bank outage pushed UPI failures to 23% in August; customers with 3+ failures retained 17 points worse.
5. **Electronics, Travel and Fashion are 59% of TPV but 83% of revenue.** Grocery has the most transactions and 2% of revenue.
6. **Demand peaks 7–10 pm, on weekends (+23% Sunday), on salary days (+15%) and in the festive season (+34–42%).**
7. **Tier 2/3 cities are growing fastest** (Tier 3 active customers +75% half-on-half) with smaller tickets and 82% UPI use.

## Results

| Metric | Value |
|---|---|
| Transactions analysed | 753,170 (720,976 successful) |
| Total TPV | ₹89.2 Cr |
| Average transaction value | ₹1,237 |
| Success rate | 95.7% |
| Active customers | 19,145 |
| SQL queries | 30, all tested on MySQL 8.0 |
| Segments | 5 (RFM + K-Means) |
| Churn model | AUC 0.83 on hold-out data |
| Forecast accuracy | 4.7% MAPE on 28-day hold-out |

## How to run

```bash
git clone https://github.com/sandeepsahoo15/digital-payments-analytics.git
cd digital-payments-analytics
pip install -r requirements.txt

# 1. Generate and clean the data (or skip generation: data/raw/ is already in the repo)
python python/00_generate_data.py
python python/01_data_cleaning.py

# 2. Load MySQL and run the SQL analyses (run from the repository root)
#    MySQL 8 blocks loading local files by default, so allow it once first
mysql -u root -p -e "SET GLOBAL local_infile = 1"
mysql --local-infile=1 -u root -p < sql/00_schema.sql
MYSQL_PASSWORD=yourpassword python python/sql_runner.py

# 3. Python analysis
python python/02_eda.py
python python/03_customer_segmentation.py
python python/04_transaction_forecasting.py

# Or all of the above in one go:
python python/run_pipeline.py --skip-generate
```

On Windows PowerShell, use these for the last two commands of step 2:

```powershell
cmd /c "mysql --local-infile=1 -u root -p < sql\00_schema.sql"
$env:MYSQL_PASSWORD = "yourpassword"; python python/sql_runner.py
```

`data/processed/transactions_clean.csv` (113 MB) is not committed because of GitHub's file-size limit; step 1 recreates it. The compressed copy, `transactions_clean.csv.gz`, is in the repo, and Power BI reads it on refresh.

## Future Improvements

- Replace the synthetic data with a real public dataset or production data, keeping the same pipeline.
- Add customer acquisition cost per channel to compute payback periods.
- Measure the win-back campaign with an A/B test instead of inferring effects from regression.
- Try gradient-boosted churn models (XGBoost/LightGBM) with SHAP explanations, compared with the logistic baseline.
- Forecast at hourly level for capacity planning, and per bank to detect outages early.
- Schedule the pipeline (Airflow or cron) and publish the Power BI report with scheduled refresh.

## License

MIT, see [LICENSE](LICENSE).
