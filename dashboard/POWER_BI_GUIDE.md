# Power BI dashboard guide

`payment_analytics.pbix` is the finished four-page report, with its data inside. Open it in Power BI Desktop; nothing else is needed to view it.

`payment_analytics_pbip/` is the same report saved as a Power BI Project: the data model, the 46 DAX measures and every page as text files, so changes can be reviewed in Git.

## Refresh the data

1. Run `python python/run_pipeline.py` to rebuild the files in `data/processed/` and `outputs/forecasting/`.
2. In Power BI Desktop, choose **Home > Transform data > Edit parameters** and set `RepoFolder` to the folder that holds this repository on your computer.
3. Choose **Home > Refresh**.

The project version (`.pbip`) ships without data, so set `RepoFolder` and refresh once after opening it.

## Data model

| Table | One row per | Source |
|---|---|---|
| `transactions_clean` | payment attempt (753,170) | `data/processed/transactions_clean.csv.gz` |
| `customers_clean` | customer (20,000) | `data/processed/customers_clean.csv` |
| `customer_segments` | paying customer (19,145), with RFM scores and segment | `data/processed/customer_segments.csv` |
| `merchants_clean` | merchant | `data/processed/merchants_clean.csv` |
| `forecast_daily` | date: actual, test prediction, forecast, 80% interval | `data/processed/forecast_daily.csv` |
| `forecast_horizons` | 30, 60 and 90-day horizon | `outputs/forecasting/forecast_horizons.csv` |
| `Date` | day, December 2025 to February 2027 | built in Power Query |

`transaction_id` and the exact timestamp are left out of the model to keep the file small (11 MB).

Relationships:

- `transactions_clean[customer_id]` → `customers_clean[customer_id]`, many to one
- `customer_segments[customer_id]` ↔ `customers_clean[customer_id]`, one to one, filters both ways
- `transactions_clean[merchant_id]` → `merchants_clean[merchant_id]`, many to one
- `transactions_clean[transaction_date]` → `Date[Date]`, many to one
- `forecast_daily[date]` → `Date[Date]`, many to one

## Pages

1. **Executive Overview:** six KPI cards; TPV, successful transactions, failure rate and net revenue by month; TPV by merchant category; key findings.
2. **Customer Intelligence:** customer and TPV share by segment; recency against spend for each customer; payment frequency; share of sign-ups still active by channel and month; top 20 customers.
3. **Transaction Analytics:** weekday by hour heatmap; failure reasons; UPI success rate by partner bank; TPV by state and payment method.
4. **Forecasting:** daily actual, test prediction and forecast with the 80% interval; 30, 60 and 90-day totals; average forecast by weekday.

The Month, City tier and Payment method filters stay in sync between pages 1 and 3. City tier also carries over to page 2. The text box on page 1 is written by hand and does not change with filters.

The look comes from `payments_theme.json`.

## DAX measures

```DAX
-- All payment attempts, successful or not.
Total Transactions = COUNTROWS ( transactions_clean )

-- Attempts that went through.
Successful Transactions = CALCULATE ( [Total Transactions], transactions_clean[is_success] = 1 )

-- Attempts that failed.
Failed Transactions = [Total Transactions] - [Successful Transactions]

-- Successful attempts divided by all attempts.
Success Rate = DIVIDE ( [Successful Transactions], [Total Transactions] )

-- Failed attempts divided by all attempts.
Failure Rate = DIVIDE ( [Failed Transactions], [Total Transactions] )

-- Attempts in thousands, for the hourly heatmap.
Attempts (K) = DIVIDE ( [Total Transactions], 1000 )

-- Failures caused by the bank or the network.
Technical Failures = CALCULATE ( [Total Transactions], transactions_clean[failure_type] = "Technical" )

-- Technical failures divided by all failures.
Technical Failure Share = DIVIDE ( [Technical Failures], [Failed Transactions] )

-- Share of attempts made by UPI.
UPI Share = DIVIDE ( CALCULATE ( [Total Transactions], transactions_clean[payment_method] = "UPI" ), [Total Transactions] )

-- Total payment value of successful transactions.
TPV = CALCULATE ( SUM ( transactions_clean[amount] ), transactions_clean[is_success] = 1 )

-- TPV in crore rupees.
TPV (₹ Cr) = DIVIDE ( [TPV], 10000000 )

-- TPV per successful transaction.
Avg Transaction Value = DIVIDE ( [TPV], [Successful Transactions] )

-- Category share of the selected TPV.
TPV Share = DIVIDE ( [TPV], CALCULATE ( [TPV], ALLSELECTED ( transactions_clean[merchant_category] ) ) )

-- Merchant fees earned.
Fee Revenue = SUM ( transactions_clean[merchant_fee] )

-- Cashback paid out.
Cashback Cost = SUM ( transactions_clean[cashback] )

-- Fees minus cashback.
Net Revenue = [Fee Revenue] - [Cashback Cost]

-- Net revenue in lakh rupees.
Net Revenue (₹ Lakh) = DIVIDE ( [Net Revenue], 100000 )

-- Customers with at least one successful payment.
Active Customers = CALCULATE ( DISTINCTCOUNT ( transactions_clean[customer_id] ), transactions_clean[is_success] = 1 )

-- Successful payments per active customer.
Txns per Customer = DIVIDE ( [Successful Transactions], [Active Customers] )

-- Share of TPV from returning customers.
Returning Customer TPV % = DIVIDE ( CALCULATE ( [TPV], transactions_clean[customer_type] = "Returning" ), [TPV] )

-- Customers active in the period divided by everyone who had signed up by its end.
Active Share of Sign-ups =
VAR LastDay = MAX ( 'Date'[Date] )
VAR SignedUp = CALCULATE ( COUNTROWS ( customers_clean ), customers_clean[signup_date] <= LastDay )
RETURN DIVIDE ( [Active Customers], SignedUp )

-- TPV one month earlier.
TPV PM = CALCULATE ( [TPV], DATEADD ( 'Date'[Date], -1, MONTH ) )

-- Month-on-month change in TPV. Use it by month.
TPV MoM % = IF ( NOT ISBLANK ( [TPV] ), DIVIDE ( [TPV] - [TPV PM], [TPV PM] ) )

-- Successful transactions one month earlier.
Transactions PM = CALCULATE ( [Successful Transactions], DATEADD ( 'Date'[Date], -1, MONTH ) )

-- Month-on-month change in successful transactions.
Transactions MoM % = IF ( NOT ISBLANK ( [Successful Transactions] ), DIVIDE ( [Successful Transactions] - [Transactions PM], [Transactions PM] ) )

-- Active customers one month earlier.
Active Customers PM = CALCULATE ( [Active Customers], DATEADD ( 'Date'[Date], -1, MONTH ) )

-- Month-on-month change in active customers.
Active Customers MoM % = IF ( NOT ISBLANK ( [Active Customers] ), DIVIDE ( [Active Customers] - [Active Customers PM], [Active Customers PM] ) )

-- TPV change in the last month of the selection, for cards.
TPV MoM % (Latest Month) =
VAR LastDay = CALCULATE ( MAX ( transactions_clean[transaction_date] ) )
VAR MonthStart = DATE ( YEAR ( LastDay ), MONTH ( LastDay ), 1 )
VAR ThisMonth = CALCULATE ( [TPV], REMOVEFILTERS ( 'Date' ), DATESBETWEEN ( 'Date'[Date], MonthStart, EOMONTH ( MonthStart, 0 ) ) )
VAR PriorMonth = CALCULATE ( [TPV], REMOVEFILTERS ( 'Date' ), DATESBETWEEN ( 'Date'[Date], EDATE ( MonthStart, -1 ), MonthStart - 1 ) )
RETURN DIVIDE ( ThisMonth - PriorMonth, PriorMonth )

-- Customers in the segment.
Segment Customers = DISTINCTCOUNT ( customer_segments[customer_id] )

-- Segment share of customers.
Segment Customer Share = DIVIDE ( [Segment Customers], CALCULATE ( [Segment Customers], ALL ( customer_segments[segment] ) ) )

-- Segment share of TPV.
Segment TPV Share = DIVIDE ( SUM ( customer_segments[monetary] ), CALCULATE ( SUM ( customer_segments[monetary] ), ALL ( customer_segments[segment] ) ) )

-- TPV share of the High-value segment.
High-value TPV Share = CALCULATE ( [Segment TPV Share], customer_segments[segment] = "High-value" )

-- TPV share of the At-risk segment.
At-risk TPV Share = CALCULATE ( [Segment TPV Share], customer_segments[segment] = "At-risk" )

-- Days since the last payment.
Customer Recency = AVERAGE ( customer_segments[recency_days] )

-- Lifetime TPV of the customer.
Customer Spend = SUM ( customer_segments[monetary] )

-- Actual daily attempts.
Actual Volume = SUM ( forecast_daily[actual_attempts] )

-- What the model predicted for the 28 days held back for testing.
Hold-out Prediction = SUM ( forecast_daily[backtest_prediction] )

-- Forecast attempts.
Forecast Volume = SUM ( forecast_daily[forecast] )

-- Lower end of the 80% interval, valid for one day.
Forecast Lower 80 = SUM ( forecast_daily[lower_80] )

-- Upper end of the 80% interval, valid for one day.
Forecast Upper 80 = SUM ( forecast_daily[upper_80] )

-- Average forecast attempts per day.
Avg Daily Forecast = AVERAGE ( forecast_daily[forecast] )

-- Forecast attempts, December 2026 to February 2027.
Next 90D Forecast = CALCULATE ( [Forecast Volume], ALL ( 'Date' ) )

-- Attempts in the 90 days before the forecast.
Last 90D Actual = CALCULATE ( [Actual Volume], ALL ( 'Date' ), DATESBETWEEN ( 'Date'[Date], DATE ( 2026, 9, 2 ), DATE ( 2026, 11, 30 ) ) )

-- Forecast against the 90 days before it.
Expected Growth 90D = DIVIDE ( [Next 90D Forecast], [Last 90D Actual] ) - 1

-- Average daily error on the hold-out days.
Hold-out MAPE =
VAR TestDays = FILTER ( ALL ( forecast_daily ), NOT ISBLANK ( forecast_daily[backtest_prediction] ) )
RETURN AVERAGEX ( TestDays, DIVIDE ( ABS ( forecast_daily[actual_attempts] - forecast_daily[backtest_prediction] ), forecast_daily[actual_attempts] ) )

-- The day with the highest forecast.
Peak Forecast Day =
VAR Peak = TOPN ( 1, ALL ( forecast_daily ), forecast_daily[forecast], DESC )
RETURN FORMAT ( MAXX ( Peak, forecast_daily[date] ), "d mmm yyyy" )
```
