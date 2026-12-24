-- =====================================================================
-- 02_customer_analysis.sql  |  Customer behaviour: frequency, spend, top
-- customers, repeat use, retention, lifetime value, RFM, channel quality
-- Analysis date: 2026-11-30 (last day of data)
-- =====================================================================
USE digital_payments;

-- @name: cust_01_frequency_distribution
-- Q: How many successful transactions does a typical customer make? (CASE bucketing)
WITH per_customer AS (
    SELECT customer_id, SUM(is_success) AS txns
    FROM transactions
    GROUP BY customer_id
)
SELECT CASE WHEN txns = 0   THEN '0'
            WHEN txns <= 5  THEN '1-5'
            WHEN txns <= 20 THEN '6-20'
            WHEN txns <= 50 THEN '21-50'
            WHEN txns <= 100 THEN '51-100'
            ELSE '100+' END                                   AS txn_bucket,
       COUNT(*)                                               AS customers,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)       AS pct_of_customers
FROM per_customer
GROUP BY txn_bucket
ORDER BY MIN(txns);

-- @name: cust_02_spend_summary
-- Q: What does customer spend look like? (per-customer metrics, then distribution)
WITH per_customer AS (
    SELECT customer_id,
           SUM(is_success)                                       AS txns,
           SUM(CASE WHEN is_success = 1 THEN amount ELSE 0 END)  AS spend
    FROM transactions
    GROUP BY customer_id
    HAVING SUM(is_success) > 0
),
ranked AS (
    SELECT spend, NTILE(4) OVER (ORDER BY spend) AS quartile FROM per_customer
)
SELECT quartile                         AS spend_quartile,
       COUNT(*)                         AS customers,
       ROUND(MIN(spend), 0)             AS min_spend_inr,
       ROUND(AVG(spend), 0)             AS avg_spend_inr,
       ROUND(MAX(spend), 0)             AS max_spend_inr
FROM ranked
GROUP BY quartile
ORDER BY quartile;

-- @name: cust_03_top_customers
-- Q: Who are the top 20 customers by TPV, and where do they rank in their city? (RANK, PARTITION BY)
WITH per_customer AS (
    SELECT t.customer_id, c.city, c.city_tier, c.acquisition_channel,
           SUM(t.is_success)                                        AS txns,
           SUM(CASE WHEN t.is_success = 1 THEN t.amount ELSE 0 END) AS tpv,
           COUNT(DISTINCT t.merchant_category)                      AS categories_used,
           MAX(t.transaction_date)                                  AS last_txn_date
    FROM transactions t
    JOIN customers c ON c.customer_id = t.customer_id
    GROUP BY t.customer_id, c.city, c.city_tier, c.acquisition_channel
)
SELECT *
FROM (
    SELECT customer_id, city, city_tier, acquisition_channel, txns, ROUND(tpv, 0) AS tpv_inr,
           categories_used, last_txn_date,
           RANK() OVER (ORDER BY tpv DESC)                     AS overall_rank,
           RANK() OVER (PARTITION BY city ORDER BY tpv DESC)   AS rank_in_city
    FROM per_customer
) r
WHERE overall_rank <= 20
ORDER BY overall_rank;

-- @name: cust_04_repeat_customers
-- Q: What share of customers come back after their first month? (subquery)
SELECT COUNT(*)                                                           AS customers_with_a_payment,
       SUM(active_months >= 2)                                            AS repeat_customers,
       ROUND(100 * SUM(active_months >= 2) / COUNT(*), 1)                 AS repeat_rate_pct,
       ROUND(AVG(active_months), 2)                                       AS avg_active_months
FROM (
    SELECT customer_id, COUNT(DISTINCT txn_month) AS active_months
    FROM transactions
    WHERE is_success = 1
    GROUP BY customer_id
) AS customer_months;

-- @name: cust_05_cohort_retention
-- Q: Of customers who first paid in month X, what % are still paying N months later?
WITH first_month AS (
    SELECT customer_id, MIN(txn_month) AS cohort
    FROM transactions WHERE is_success = 1
    GROUP BY customer_id
),
activity AS (
    SELECT DISTINCT customer_id, txn_month
    FROM transactions WHERE is_success = 1
),
cohort_activity AS (
    SELECT f.cohort,
           PERIOD_DIFF(REPLACE(a.txn_month, '-', ''), REPLACE(f.cohort, '-', '')) AS month_number,
           a.customer_id
    FROM activity a
    JOIN first_month f ON f.customer_id = a.customer_id
),
cohort_size AS (
    SELECT cohort, COUNT(*) AS cohort_customers FROM first_month GROUP BY cohort
)
SELECT ca.cohort, cs.cohort_customers, ca.month_number,
       COUNT(DISTINCT ca.customer_id)                                       AS active_customers,
       ROUND(100 * COUNT(DISTINCT ca.customer_id) / cs.cohort_customers, 1)  AS retention_pct
FROM cohort_activity ca
JOIN cohort_size cs ON cs.cohort = ca.cohort
WHERE ca.month_number BETWEEN 0 AND 6
GROUP BY ca.cohort, cs.cohort_customers, ca.month_number
ORDER BY ca.cohort, ca.month_number;

-- @name: cust_06_lifetime_value
-- Q: What is the average customer lifetime value, by acquisition channel?
--    (lifetime = months between first and last payment + 1)
WITH per_customer AS (
    SELECT t.customer_id, c.acquisition_channel,
           SUM(CASE WHEN t.is_success = 1 THEN t.amount ELSE 0 END)                AS tpv,
           SUM(t.merchant_fee) - SUM(t.cashback)                                    AS net_revenue,
           PERIOD_DIFF(REPLACE(MAX(t.txn_month), '-', ''), REPLACE(MIN(t.txn_month), '-', '')) + 1 AS lifetime_months,
           MAX(t.transaction_date)                                                  AS last_txn
    FROM transactions t
    JOIN customers c ON c.customer_id = t.customer_id
    GROUP BY t.customer_id, c.acquisition_channel
)
SELECT acquisition_channel,
       COUNT(*)                                              AS customers,
       ROUND(AVG(tpv), 0)                                    AS avg_lifetime_tpv_inr,
       ROUND(AVG(net_revenue), 1)                            AS avg_net_revenue_inr,
       ROUND(AVG(lifetime_months), 2)                        AS avg_lifetime_months,
       ROUND(AVG(tpv / lifetime_months), 0)                  AS avg_monthly_tpv_inr,
       ROUND(100 * AVG(last_txn >= '2026-10-01'), 1)         AS pct_active_last_60d
FROM per_customer
GROUP BY acquisition_channel
ORDER BY avg_lifetime_tpv_inr DESC;

-- @name: cust_07_rfm_scores
-- Q: SQL version of RFM scoring: score each customer 1-5 on Recency, Frequency, Monetary (NTILE)
-- customer_id breaks ties, so every run gives the same scores
WITH rfm AS (
    SELECT customer_id,
           DATEDIFF('2026-11-30', MAX(transaction_date)) AS recency_days,
           COUNT(*)                                       AS frequency,
           SUM(amount)                                    AS monetary
    FROM transactions
    WHERE is_success = 1
    GROUP BY customer_id
),
scored AS (
    SELECT customer_id, recency_days, frequency, monetary,
           NTILE(5) OVER (ORDER BY recency_days DESC, customer_id) AS r_score,   -- recent = 5
           NTILE(5) OVER (ORDER BY frequency, customer_id)         AS f_score,
           NTILE(5) OVER (ORDER BY monetary, customer_id)          AS m_score
    FROM rfm
)
SELECT CASE WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champions'
            WHEN r_score >= 3 AND f_score >= 3                  THEN 'Loyal'
            WHEN r_score <= 2 AND m_score >= 4                  THEN 'At Risk - High Value'
            WHEN r_score <= 2 AND f_score <= 2                  THEN 'Hibernating'
            WHEN r_score >= 4 AND f_score <= 2                  THEN 'New / Promising'
            ELSE 'Needs Attention' END                          AS rfm_segment,
       COUNT(*)                                                 AS customers,
       ROUND(AVG(recency_days), 0)                              AS avg_recency_days,
       ROUND(AVG(frequency), 1)                                 AS avg_frequency,
       ROUND(AVG(monetary), 0)                                  AS avg_monetary_inr,
       ROUND(100 * SUM(monetary) / (SELECT SUM(amount) FROM transactions WHERE is_success = 1), 1) AS tpv_share_pct
FROM scored
GROUP BY rfm_segment
ORDER BY tpv_share_pct DESC;

-- @name: cust_08_pareto
-- Q: How concentrated is TPV? Share from each customer decile (NTILE + running SUM)
WITH c AS (
    SELECT customer_id, SUM(amount) AS tpv
    FROM transactions WHERE is_success = 1
    GROUP BY customer_id
),
d AS (SELECT tpv, NTILE(10) OVER (ORDER BY tpv DESC) AS decile FROM c)
SELECT decile,
       COUNT(*)                                                                         AS customers,
       ROUND(100 * SUM(tpv) / (SELECT SUM(tpv) FROM c), 1)                              AS tpv_share_pct,
       ROUND(100 * SUM(SUM(tpv)) OVER (ORDER BY decile) / (SELECT SUM(tpv) FROM c), 1)  AS cumulative_share_pct
FROM d
GROUP BY decile
ORDER BY decile;

-- @name: cust_09_declining_high_value
-- Q: Which high-value customers are slowing down? Sep-Nov vs Jun-Aug spend, top-quartile spenders only.
WITH spend AS (
    SELECT customer_id,
           SUM(CASE WHEN transaction_date BETWEEN '2026-06-01' AND '2026-08-31' THEN amount ELSE 0 END) AS jun_aug,
           SUM(CASE WHEN transaction_date BETWEEN '2026-09-01' AND '2026-11-30' THEN amount ELSE 0 END) AS sep_nov
    FROM transactions
    WHERE is_success = 1
    GROUP BY customer_id
),
q AS (
    SELECT s.*, NTILE(4) OVER (ORDER BY jun_aug) AS jun_aug_quartile FROM spend s
)
SELECT CASE WHEN sep_nov = 0               THEN 'Stopped (0 spend)'
            WHEN sep_nov < 0.5 * jun_aug   THEN 'Dropped > 50%'
            WHEN sep_nov < jun_aug         THEN 'Dropped < 50%'
            ELSE 'Stable or growing' END                                 AS trend,
       COUNT(*)                                                          AS customers,
       ROUND(SUM(jun_aug), 0)                                            AS jun_aug_tpv_inr,
       ROUND(SUM(sep_nov), 0)                                            AS sep_nov_tpv_inr,
       ROUND(SUM(jun_aug) - SUM(sep_nov), 0)                             AS tpv_lost_inr
FROM q
WHERE jun_aug_quartile = 4
GROUP BY trend
ORDER BY customers DESC;

-- @name: cust_10_channel_by_tier
-- Q: Which acquisition channels bring sticky customers, in each city tier?
SELECT c.city_tier, c.acquisition_channel,
       COUNT(DISTINCT c.customer_id)                                                   AS customers,
       ROUND(100 * COUNT(DISTINCT CASE WHEN t.transaction_date >= '2026-10-01' AND t.is_success = 1
                                       THEN t.customer_id END) / COUNT(DISTINCT c.customer_id), 1) AS pct_active_last_60d
FROM customers c
LEFT JOIN transactions t ON t.customer_id = c.customer_id
GROUP BY c.city_tier, c.acquisition_channel
ORDER BY c.city_tier, pct_active_last_60d DESC;
