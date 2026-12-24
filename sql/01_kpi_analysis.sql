-- =====================================================================
-- 01_kpi_analysis.sql  |  Business KPIs: volume, TPV, ATV, success rate,
--                         active customers, growth
-- TPV = Total Payment Value = sum of SUCCESSFUL payment amounts.
-- Each query starts with "-- @name:" so python/sql_runner.py can export it.
-- =====================================================================
USE digital_payments;

-- @name: kpi_01_headline
-- Q: What are the headline numbers for the full 12 months?
SELECT
    COUNT(*)                                                   AS total_transactions,
    SUM(is_success)                                            AS successful_transactions,
    SUM(1 - is_success)                                        AS failed_transactions,
    ROUND(100 * AVG(is_success), 2)                            AS success_rate_pct,
    ROUND(SUM(CASE WHEN is_success = 1 THEN amount END), 0)    AS tpv_inr,
    ROUND(AVG(CASE WHEN is_success = 1 THEN amount END), 2)    AS avg_transaction_value_inr,
    COUNT(DISTINCT CASE WHEN is_success = 1 THEN customer_id END) AS active_customers,
    ROUND(SUM(merchant_fee), 0)                                AS merchant_fee_revenue_inr,
    ROUND(SUM(cashback), 0)                                    AS cashback_cost_inr
FROM transactions;

-- @name: kpi_02_monthly
-- Q: How do the core KPIs trend month by month?
SELECT
    txn_month,
    COUNT(*)                                                   AS total_transactions,
    SUM(is_success)                                            AS successful_transactions,
    ROUND(100 * AVG(is_success), 2)                            AS success_rate_pct,
    ROUND(SUM(CASE WHEN is_success = 1 THEN amount END), 0)    AS tpv_inr,
    ROUND(AVG(CASE WHEN is_success = 1 THEN amount END), 2)    AS avg_transaction_value_inr,
    COUNT(DISTINCT CASE WHEN is_success = 1 THEN customer_id END) AS active_customers,
    ROUND(SUM(merchant_fee), 0)                                AS merchant_fee_revenue_inr,
    ROUND(SUM(cashback), 0)                                    AS cashback_cost_inr,
    ROUND(SUM(merchant_fee) - SUM(cashback), 0)                AS net_revenue_inr
FROM transactions
GROUP BY txn_month
ORDER BY txn_month;

-- @name: kpi_03_mom_growth
-- Q: What is month-over-month growth in volume, TPV and active customers? (LAG window)
WITH monthly AS (
    SELECT txn_month,
           SUM(is_success)                                         AS txns,
           SUM(CASE WHEN is_success = 1 THEN amount ELSE 0 END)    AS tpv,
           COUNT(DISTINCT CASE WHEN is_success = 1 THEN customer_id END) AS active_customers
    FROM transactions
    GROUP BY txn_month
)
SELECT txn_month,
       txns,
       ROUND(100 * (txns - LAG(txns) OVER (ORDER BY txn_month)) / LAG(txns) OVER (ORDER BY txn_month), 1)                         AS txn_growth_pct,
       ROUND(tpv, 0)                                                                         AS tpv_inr,
       ROUND(100 * (tpv - LAG(tpv) OVER (ORDER BY txn_month)) / LAG(tpv) OVER (ORDER BY txn_month), 1)                             AS tpv_growth_pct,
       active_customers,
       ROUND(100 * (active_customers - LAG(active_customers) OVER (ORDER BY txn_month)) / LAG(active_customers) OVER (ORDER BY txn_month), 1) AS active_growth_pct,
       ROUND(SUM(tpv) OVER (ORDER BY txn_month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 0) AS cumulative_tpv_inr
FROM monthly
ORDER BY txn_month;

-- @name: kpi_04_new_vs_returning
-- Q: How much of each month's activity comes from new vs returning customers?
SELECT txn_month,
       COUNT(DISTINCT CASE WHEN customer_type = 'New'       AND is_success = 1 THEN customer_id END) AS new_customers,
       COUNT(DISTINCT CASE WHEN customer_type = 'Returning' AND is_success = 1 THEN customer_id END) AS returning_customers,
       ROUND(100 * SUM(CASE WHEN customer_type = 'Returning' AND is_success = 1 THEN amount ELSE 0 END)
                 / SUM(CASE WHEN is_success = 1 THEN amount ELSE 0 END), 1)                            AS returning_tpv_share_pct
FROM transactions
GROUP BY txn_month
ORDER BY txn_month;

-- @name: kpi_05_quarterly_vs_target
-- Q: Did each month beat the trailing 3-month average TPV? (moving-average window)
WITH m AS (
    SELECT txn_month, SUM(CASE WHEN is_success = 1 THEN amount ELSE 0 END) AS tpv
    FROM transactions GROUP BY txn_month
)
SELECT txn_month,
       ROUND(tpv, 0) AS tpv_inr,
       ROUND(AVG(tpv) OVER (ORDER BY txn_month ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING), 0) AS trailing_3m_avg_inr,
       CASE WHEN tpv > AVG(tpv) OVER (ORDER BY txn_month ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING)
            THEN 'Above trend' ELSE 'Below trend' END AS vs_trend
FROM m
ORDER BY txn_month;
