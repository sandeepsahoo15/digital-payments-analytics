-- =====================================================================
-- 03_business_analysis.sql  |  Categories, geography, payment methods,
-- failures, peak periods, monthly trends, campaign ROI
-- =====================================================================
USE digital_payments;

-- @name: biz_01_category_performance
-- Q: Which categories drive volume, TPV and revenue? (Volume is not profit.)
SELECT t.merchant_category,
       SUM(t.is_success)                                                     AS successful_txns,
       ROUND(SUM(CASE WHEN t.is_success = 1 THEN t.amount END), 0)           AS tpv_inr,
       ROUND(AVG(CASE WHEN t.is_success = 1 THEN t.amount END), 0)           AS avg_txn_value_inr,
       ROUND(100 * AVG(t.is_success), 2)                                     AS success_rate_pct,
       ROUND(SUM(t.merchant_fee), 0)                                         AS fee_revenue_inr,
       ROUND(100 * SUM(CASE WHEN t.is_success = 1 THEN t.amount END)
             / SUM(SUM(CASE WHEN t.is_success = 1 THEN t.amount END)) OVER (), 1)  AS tpv_share_pct,
       ROUND(100 * SUM(t.merchant_fee) / SUM(SUM(t.merchant_fee)) OVER (), 1)       AS revenue_share_pct
FROM transactions t
GROUP BY t.merchant_category
ORDER BY tpv_inr DESC;

-- @name: biz_02_high_value_categories
-- Q: Which categories have an average ticket above the overall average? (scalar subquery)
SELECT merchant_category,
       ROUND(AVG(amount), 0)                                                       AS avg_txn_value_inr,
       ROUND(AVG(amount) / (SELECT AVG(amount) FROM transactions WHERE is_success = 1), 2) AS vs_overall_avg
FROM transactions
WHERE is_success = 1
GROUP BY merchant_category
HAVING AVG(amount) > (SELECT AVG(amount) FROM transactions WHERE is_success = 1)
ORDER BY avg_txn_value_inr DESC;

-- @name: biz_03_city_performance
-- Q: How does each city perform, and how does it rank within its tier? (JOIN + RANK OVER PARTITION)
WITH city_stats AS (
    SELECT c.city, c.state, c.city_tier,
           COUNT(DISTINCT CASE WHEN t.is_success = 1 THEN t.customer_id END)  AS active_customers,
           SUM(t.is_success)                                                  AS successful_txns,
           SUM(CASE WHEN t.is_success = 1 THEN t.amount ELSE 0 END)           AS tpv,
           AVG(CASE WHEN t.is_success = 1 THEN t.amount END)                  AS atv,
           AVG(t.is_success)                                                  AS success_rate,
           AVG(CASE WHEN t.payment_method = 'UPI' THEN 1 ELSE 0 END)          AS upi_share
    FROM transactions t
    JOIN customers c ON c.customer_id = t.customer_id
    GROUP BY c.city, c.state, c.city_tier
)
SELECT city, state, city_tier, active_customers, successful_txns,
       ROUND(tpv, 0)                                          AS tpv_inr,
       ROUND(atv, 0)                                          AS avg_txn_value_inr,
       ROUND(100 * success_rate, 2)                           AS success_rate_pct,
       ROUND(100 * upi_share, 1)                              AS upi_share_pct,
       RANK() OVER (PARTITION BY city_tier ORDER BY tpv DESC) AS rank_in_tier,
       ROUND(100 * tpv / SUM(tpv) OVER (), 1)                 AS tpv_share_pct
FROM city_stats
ORDER BY tpv DESC;

-- @name: biz_04_state_performance
-- Q: State-wise TPV and growth from H1 (Dec-May) to H2 (Jun-Nov)
SELECT state,
       ROUND(SUM(CASE WHEN is_success = 1 THEN amount ELSE 0 END), 0)                                AS tpv_inr,
       ROUND(SUM(CASE WHEN is_success = 1 AND transaction_date <  '2026-06-01' THEN amount ELSE 0 END), 0) AS h1_tpv_inr,
       ROUND(SUM(CASE WHEN is_success = 1 AND transaction_date >= '2026-06-01' THEN amount ELSE 0 END), 0) AS h2_tpv_inr,
       ROUND(100 * (SUM(CASE WHEN is_success = 1 AND transaction_date >= '2026-06-01' THEN amount ELSE 0 END)
                  / NULLIF(SUM(CASE WHEN is_success = 1 AND transaction_date < '2026-06-01' THEN amount ELSE 0 END), 0) - 1), 1) AS h2_vs_h1_growth_pct
FROM transactions
GROUP BY state
ORDER BY tpv_inr DESC;

-- @name: biz_05_tier_mix
-- Q: How are Tier 2/3 cities changing the mix? (customers, ticket size, UPI share by half-year)
SELECT CASE WHEN t.transaction_date < '2026-06-01' THEN 'H1 Dec25-May26' ELSE 'H2 Jun26-Nov26' END AS period,
       c.city_tier,
       COUNT(DISTINCT t.customer_id)                                  AS active_customers,
       ROUND(SUM(t.amount), 0)                                        AS tpv_inr,
       ROUND(AVG(t.amount), 0)                                        AS avg_txn_value_inr,
       ROUND(100 * AVG(t.payment_method = 'UPI'), 1)                  AS upi_share_pct
FROM transactions t
JOIN customers c ON c.customer_id = t.customer_id
WHERE t.is_success = 1
GROUP BY period, c.city_tier
ORDER BY period, c.city_tier;

-- @name: biz_06_payment_method
-- Q: How does each payment method perform? Volume, value, ticket size and reliability.
SELECT payment_method,
       COUNT(*)                                                        AS attempts,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)                AS share_of_attempts_pct,
       ROUND(SUM(CASE WHEN is_success = 1 THEN amount END), 0)         AS tpv_inr,
       ROUND(AVG(CASE WHEN is_success = 1 THEN amount END), 0)         AS avg_txn_value_inr,
       ROUND(100 * (1 - AVG(is_success)), 2)                           AS failure_rate_pct
FROM transactions
GROUP BY payment_method
ORDER BY attempts DESC;

-- @name: biz_07_failure_reasons
-- Q: Why do payments fail? Technical (fixable by us/banks) vs user-side.
SELECT failure_reason,
       CASE WHEN failure_reason IN ('Bank server down', 'Timeout') THEN 'Technical' ELSE 'User-side' END AS failure_type,
       COUNT(*)                                               AS failures,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)       AS share_pct
FROM transactions
WHERE transaction_status = 'Failed'
GROUP BY failure_reason
ORDER BY failures DESC;

-- @name: biz_08_failure_by_bank_month
-- Q: Is any partner bank driving failures? UPI failure rate by bank and month.
SELECT txn_month, upi_bank,
       COUNT(*)                                     AS upi_attempts,
       ROUND(100 * (1 - AVG(is_success)), 2)        AS failure_rate_pct
FROM transactions
WHERE payment_method = 'UPI'
GROUP BY txn_month, upi_bank
ORDER BY txn_month, upi_bank;

-- @name: biz_09_failure_by_device
-- Q: Do failure rates differ by device?
SELECT device_type,
       COUNT(*)                                     AS attempts,
       ROUND(100 * (1 - AVG(is_success)), 2)        AS failure_rate_pct
FROM transactions
GROUP BY device_type
ORDER BY failure_rate_pct DESC;

-- @name: biz_10_failure_impact_on_retention
-- Q: Do customers who hit failures stop using us? Aug-2026 failures vs activity in Oct-Nov.
WITH aug AS (
    SELECT customer_id, SUM(1 - is_success) AS aug_failures
    FROM transactions
    WHERE txn_month = '2026-08'
    GROUP BY customer_id
)
SELECT CASE WHEN aug_failures = 0 THEN '0 failures'
            WHEN aug_failures = 1 THEN '1 failure'
            WHEN aug_failures = 2 THEN '2 failures'
            ELSE '3+ failures' END                                      AS aug_failure_bucket,
       COUNT(*)                                                         AS customers,
       ROUND(100 * AVG(customer_id IN (SELECT customer_id FROM transactions
                                       WHERE is_success = 1 AND transaction_date >= '2026-10-01')), 1) AS pct_active_oct_nov
FROM aug
GROUP BY aug_failure_bucket
ORDER BY aug_failure_bucket;

-- @name: biz_11_peak_hours
-- Q: When in the day do payments peak? (for capacity and campaign timing)
SELECT txn_hour,
       COUNT(*)                                                   AS attempts,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)           AS share_pct,
       ROUND(100 * (1 - AVG(is_success)), 2)                      AS failure_rate_pct,
       RANK() OVER (ORDER BY COUNT(*) DESC)                       AS busiest_rank
FROM transactions
GROUP BY txn_hour
ORDER BY txn_hour;

-- @name: biz_12_peak_days
-- Q: Which weekdays and which parts of the month are busiest? (index: average day = 100)
WITH daily AS (
    SELECT transaction_date, weekday, DAY(transaction_date) AS dom, COUNT(*) AS attempts
    FROM transactions
    WHERE transaction_date >= '2026-06-01'          -- steady-state period, after the campaign ramp
    GROUP BY transaction_date, weekday
)
SELECT 'Weekday' AS dimension, weekday AS bucket,
       ROUND(100 * AVG(attempts) / (SELECT AVG(attempts) FROM daily), 1) AS volume_index
FROM daily GROUP BY weekday
UNION ALL
SELECT 'Day of month',
       CASE WHEN dom <= 5 THEN 'Day 1-5 (salary)' WHEN dom >= 26 THEN 'Day 26-31 (month-end)' ELSE 'Day 6-25' END,
       ROUND(100 * AVG(attempts) / (SELECT AVG(attempts) FROM daily), 1)
FROM daily GROUP BY 2
ORDER BY dimension, volume_index DESC;

-- @name: biz_13_monthly_category_trend
-- Q: Monthly TPV by category, as a pivot (CASE WHEN columns), for trend spotting
SELECT txn_month,
       ROUND(SUM(CASE WHEN merchant_category = 'Grocery'          THEN amount ELSE 0 END), 0) AS grocery,
       ROUND(SUM(CASE WHEN merchant_category = 'Food & Dining'    THEN amount ELSE 0 END), 0) AS food_dining,
       ROUND(SUM(CASE WHEN merchant_category = 'Recharge & Bills' THEN amount ELSE 0 END), 0) AS recharge_bills,
       ROUND(SUM(CASE WHEN merchant_category = 'Electronics'      THEN amount ELSE 0 END), 0) AS electronics,
       ROUND(SUM(CASE WHEN merchant_category = 'Fashion'          THEN amount ELSE 0 END), 0) AS fashion,
       ROUND(SUM(CASE WHEN merchant_category = 'Travel'           THEN amount ELSE 0 END), 0) AS travel,
       ROUND(SUM(CASE WHEN merchant_category = 'P2P Transfer'     THEN amount ELSE 0 END), 0) AS p2p,
       ROUND(SUM(CASE WHEN merchant_category IN ('Fuel', 'Pharmacy', 'Entertainment') THEN amount ELSE 0 END), 0) AS other
FROM transactions
WHERE is_success = 1
GROUP BY txn_month
ORDER BY txn_month;

-- @name: biz_14_festive_lift
-- Q: How big was the festive-season lift (15 Oct - 12 Nov) vs the 4 weeks before, by category?
SELECT merchant_category,
       ROUND(SUM(CASE WHEN transaction_date BETWEEN '2026-10-15' AND '2026-11-12' THEN amount ELSE 0 END) / 29, 0) AS festive_daily_tpv_inr,
       ROUND(SUM(CASE WHEN transaction_date BETWEEN '2026-09-16' AND '2026-10-14' THEN amount ELSE 0 END) / 29, 0) AS pre_festive_daily_tpv_inr,
       ROUND(100 * (SUM(CASE WHEN transaction_date BETWEEN '2026-10-15' AND '2026-11-12' THEN amount ELSE 0 END)
                  / SUM(CASE WHEN transaction_date BETWEEN '2026-09-16' AND '2026-10-14' THEN amount ELSE 0 END) - 1), 1) AS lift_pct
FROM transactions
WHERE is_success = 1
GROUP BY merchant_category
ORDER BY lift_pct DESC, merchant_category;

-- @name: biz_15_campaign_roi
-- Q: Did the Mar-May 2026 cashback campaign pay back? Campaign users vs other users who joined the same months.
WITH joiners AS (
    SELECT customer_id, acquisition_channel = 'Cashback Campaign' AS is_campaign_user
    FROM customers
    WHERE signup_date BETWEEN '2026-03-01' AND '2026-05-31'
),
value AS (
    SELECT j.customer_id, j.is_campaign_user,
           COALESCE(SUM(t.cashback), 0)                                    AS cashback,
           COALESCE(SUM(t.merchant_fee), 0)                                AS fee_revenue,
           MAX(CASE WHEN t.is_success = 1 AND t.transaction_date >= '2026-10-01' THEN 1 ELSE 0 END) AS active_now
    FROM joiners j
    LEFT JOIN transactions t ON t.customer_id = j.customer_id
    GROUP BY j.customer_id, j.is_campaign_user
)
SELECT CASE WHEN is_campaign_user = 1 THEN 'Cashback campaign' ELSE 'Other channels' END AS user_group,
       COUNT(*)                                       AS customers,
       ROUND(SUM(cashback), 0)                        AS cashback_cost_inr,
       ROUND(SUM(fee_revenue), 0)                     AS fee_revenue_inr,
       ROUND(SUM(fee_revenue) - SUM(cashback), 0)     AS net_contribution_inr,
       ROUND(100 * AVG(active_now), 1)                AS pct_active_oct_nov
FROM value
GROUP BY user_group
ORDER BY user_group;
