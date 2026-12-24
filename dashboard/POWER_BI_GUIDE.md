# Power BI dashboard: build guide

Everything the report needs is already in `data/processed/`. Follow these steps in Power BI Desktop (about 60–90 minutes), save the file as `dashboard/payment_analytics.pbix`, then export one screenshot per page into `images/`.

## 1. Load the data

**Home > Get Data > Text/CSV**, load these five files from `data/processed/`:

| Table | Grain | Key |
|---|---|---|
| `transactions_clean` | one row per payment attempt (~753K) | `transaction_id` |
| `customers_clean` | one row per customer | `customer_id` |
| `customer_segments` | one row per paying customer: RFM values, R/F/M scores, segment | `customer_id` |
| `merchants_clean` | one row per merchant | `merchant_id` |
| `forecast_daily` | one row per date: actual, hold-out prediction, forecast, 80% interval | `date` |

In Power Query, check that `transaction_date` and `date` are typed as **Date**, `amount` as **Decimal**, and `is_success` as **Whole number**.

Alternatively, connect directly to MySQL (**Get Data > MySQL database**, server `localhost`, database `digital_payments`). The CSV route is simpler and identical in content.

## 2. Date table and relationships

**Modeling > New table:**

```DAX
Date =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2025, 12, 1 ), DATE ( 2027, 2, 28 ) ),
    "Year", YEAR ( [Date] ),
    "Month", FORMAT ( [Date], "YYYY-MM" ),
    "Month Name", FORMAT ( [Date], "MMM YYYY" ),
    "Weekday", FORMAT ( [Date], "ddd" ),
    "Weekday No", WEEKDAY ( [Date], 2 ),
    "Is Weekend", WEEKDAY ( [Date], 2 ) >= 6,
    "Day Of Month", DAY ( [Date] )
)
```

Mark it as the date table (**Table tools > Mark as date table**). Sort `Month Name` by `Month`, and `Weekday` by `Weekday No`.

**Model view relationships** (many-to-one, single direction):

- `transactions_clean[customer_id]` → `customers_clean[customer_id]`
- `customer_segments[customer_id]` → `customers_clean[customer_id]` (one-to-one; set cross-filter to **Both**)
- `transactions_clean[merchant_id]` → `merchants_clean[merchant_id]`
- `transactions_clean[transaction_date]` → `Date[Date]`
- `forecast_daily[date]` → `Date[Date]`

## 3. Measures

Create an empty table called `_Measures` (**Enter data**, then delete the column) and add:

```DAX
Total Transactions = COUNTROWS ( transactions_clean )

Successful Transactions = CALCULATE ( [Total Transactions], transactions_clean[is_success] = 1 )

Failed Transactions = [Total Transactions] - [Successful Transactions]

Success Rate = DIVIDE ( [Successful Transactions], [Total Transactions] )

TPV = CALCULATE ( SUM ( transactions_clean[amount] ), transactions_clean[is_success] = 1 )

Avg Transaction Value = DIVIDE ( [TPV], [Successful Transactions] )

Active Customers =
CALCULATE ( DISTINCTCOUNT ( transactions_clean[customer_id] ), transactions_clean[is_success] = 1 )

Txns per Customer = DIVIDE ( [Successful Transactions], [Active Customers] )

Fee Revenue = SUM ( transactions_clean[merchant_fee] )

Cashback Cost = SUM ( transactions_clean[cashback] )

Net Revenue = [Fee Revenue] - [Cashback Cost]

TPV PM = CALCULATE ( [TPV], DATEADD ( 'Date'[Date], -1, MONTH ) )

TPV MoM % = DIVIDE ( [TPV] - [TPV PM], [TPV PM] )

Transactions PM = CALCULATE ( [Successful Transactions], DATEADD ( 'Date'[Date], -1, MONTH ) )

Transactions MoM % = DIVIDE ( [Successful Transactions] - [Transactions PM], [Transactions PM] )

Active Customers PM = CALCULATE ( [Active Customers], DATEADD ( 'Date'[Date], -1, MONTH ) )

Active Customers MoM % = DIVIDE ( [Active Customers] - [Active Customers PM], [Active Customers PM] )

TPV Share = DIVIDE ( [TPV], CALCULATE ( [TPV], ALLSELECTED ( transactions_clean[merchant_category] ) ) )

Technical Failures =
CALCULATE (
    [Total Transactions],
    transactions_clean[failure_reason] IN { "Bank server down", "Timeout" }
)

Returning Customer TPV % =
DIVIDE ( CALCULATE ( [TPV], transactions_clean[customer_type] = "Returning" ), [TPV] )

Segment Customers = DISTINCTCOUNT ( customer_segments[customer_id] )

Segment TPV Share =
DIVIDE ( SUM ( customer_segments[monetary] ), CALCULATE ( SUM ( customer_segments[monetary] ), ALL ( customer_segments ) ) )

Actual Volume = SUM ( forecast_daily[actual_attempts] )

Forecast Volume = SUM ( forecast_daily[forecast] )

Forecast Lower 80 = SUM ( forecast_daily[lower_80] )

Forecast Upper 80 = SUM ( forecast_daily[upper_80] )

Hold-out Prediction = SUM ( forecast_daily[backtest_prediction] )

Next 90D Forecast = CALCULATE ( [Forecast Volume], ALL ( 'Date' ) )

Last 90D Actual =
CALCULATE ( [Actual Volume], DATESBETWEEN ( 'Date'[Date], DATE ( 2026, 9, 2 ), DATE ( 2026, 11, 30 ) ) )

Expected Growth 90D = DIVIDE ( [Next 90D Forecast], [Last 90D Actual] ) - 1
```

Formats: TPV, revenue and value measures `₹#,0`; rates and MoM measures `0.0%`; counts `#,0`.

## 4. Theme

**View > Themes > Browse for themes** and pick `dashboard/payments_theme.json`. It sets the colour palette, a light grey page background, white rounded visual cards and left-aligned titles, which is what makes it look like a business dashboard rather than a default report.

Canvas: **Format > Canvas settings > 16:9, 1280 × 720.**

## 5. Pages

Use the same layout grid on every page: a 60-px header band with the page title on the left and slicers on the right (Month, City tier, Payment method), KPI cards in one row below it, then two rows of visuals. Keep at most 6–7 visuals per page.

### Page 1: Executive Overview
- **Cards (6):** Total Transactions, TPV, Avg Transaction Value, Success Rate, Active Customers, TPV MoM %. Use the new card visual with `TPV MoM %` as a reference label so each card shows its change.
- **Line and column chart:** TPV by `Date[Month Name]` (columns) with Successful Transactions on a **separate** small-multiple or a second chart; do not use a dual axis.
- **Bar chart:** TPV by `merchant_category`, sorted descending, data labels on.
- **Transaction status:** 100% stacked bar of Total Transactions by `transaction_status` per month (shows the August failure spike).
- **Text box:** three one-line takeaways, updated by hand (for example, "Cashback campaign users: 14% still active vs 56% for other channels").

### Page 2: Customer Intelligence
- **Cards:** Active Customers, Txns per Customer, Returning Customer TPV %.
- **Clustered bar:** `customer_segments[segment]` with Segment Customers and Segment TPV Share (the "25% of customers drive 54% of TPV" view).
- **Scatter:** `recency_days` (x) vs `monetary` (y, log scale), legend `segment`, details `customer_id`. This shows the RFM clusters.
- **Histogram (column chart):** customers by `F` score or by a frequency bin. Create the bin with **New group** on `customer_segments[frequency]`, bin size 10.
- **Matrix:** rows `acquisition_channel`, columns `Date[Month Name]`, values Active Customers, with conditional formatting (background colour scale). This is the retention view.
- **Table:** top 20 customers by `monetary` with `segment`, `city`, `frequency`, `recency_days` (Top N filter = 20).

### Page 3: Transaction Analytics
- **Filled map or bar chart:** TPV by `city` (set Data category to City) or by `state`.
- **Bar chart:** TPV and Avg Transaction Value by `payment_method`.
- **Matrix heatmap:** rows `Date[Weekday]`, columns `txn_hour`, values Total Transactions, background colour scale. Shows lunch and 8–9 pm peaks and weekend highs.
- **Line chart:** Success Rate by month, with `upi_bank` as legend. The partner-bank outage in August stands out.
- **Bar chart:** Failed Transactions by `failure_reason`, coloured by a calculated column "Technical / User-side".
- **Decomposition tree:** analyse TPV, explain by category, city tier, payment method, device type.

### Page 4: Forecasting
- **Cards:** Next 90D Forecast, Expected Growth 90D, plus the hold-out MAPE typed into a card (from `outputs/forecasting/model_comparison.csv`).
- **Line chart:** x = `Date[Date]`; lines = Actual Volume, Hold-out Prediction, Forecast Volume. Add the 80% interval with **Analytics pane > Error bars** (Power BI 2023+): upper bound `Forecast Upper 80`, lower bound `Forecast Lower 80`, shown as a band.
- **Table:** 30/60/90-day totals and peak day (import `outputs/forecasting/forecast_horizons.csv`).
- **Column chart:** average volume by `Date[Weekday]` for the forecast period (capacity planning by weekday).

## 6. Finish and export

1. Add a tooltip page (Category, TPV, Success Rate, Avg Transaction Value) and set it as the report tooltip.
2. Sync slicers across pages 1–3 (**View > Sync slicers**).
3. Save as `dashboard/payment_analytics.pbix`.
4. Export screenshots at 1280 × 720 to `images/powerbi_overview.png`, `images/powerbi_customers.png`, `images/powerbi_transactions.png`, `images/powerbi_forecast.png`. The README already links to these names.
