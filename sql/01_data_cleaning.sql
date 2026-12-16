-- =====================================================================
-- 01 | DATA CLEANING  (raw -> clean)
-- Issues found in profiling: duplicate rows, untrimmed / UPPER-case cities,
-- lower-case names, NULL segments, mixed date formats (YYYY-MM-DD and DD/MM/YYYY),
-- inconsistent ship_mode casing.
-- =====================================================================

-- Profiling: how dirty is the data?
SELECT 'customers_raw' AS tbl, COUNT(*) AS total_rows, COUNT(DISTINCT customer_id) AS distinct_ids,
       COUNT(*) - COUNT(DISTINCT customer_id) AS duplicate_rows,
       SUM(CASE WHEN segment IS NULL OR segment = '' THEN 1 ELSE 0 END) AS null_segment,
       SUM(CASE WHEN city <> TRIM(city) THEN 1 ELSE 0 END) AS untrimmed_city,
       SUM(CASE WHEN signup_date LIKE '__/__/____' THEN 1 ELSE 0 END) AS ddmmyyyy_dates
FROM customers_raw
UNION ALL
SELECT 'orders_raw', COUNT(*), COUNT(DISTINCT order_id), COUNT(*) - COUNT(DISTINCT order_id),
       NULL, NULL, NULL
FROM orders_raw;

-- Clean customers: dedupe with ROW_NUMBER, standardise text, unify dates
DROP TABLE IF EXISTS customers;
CREATE TABLE customers AS
WITH ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY customer_id) AS rn
    FROM customers_raw
)
SELECT customer_id,
       customer_name,                                              -- name casing fixed in Power Query (Text.Proper)
       CONCAT(UPPER(LEFT(TRIM(city),1)), LOWER(SUBSTRING(TRIM(city),2))) AS city,
       state, region,
       COALESCE(NULLIF(segment,''), 'Unknown')                     AS segment,
       CASE WHEN signup_date LIKE '__/__/____'
            THEN STR_TO_DATE(signup_date, '%d/%m/%Y')
            ELSE CAST(signup_date AS DATE) END                     AS signup_date,
       acquisition_channel
FROM ranked
WHERE rn = 1;

-- Clean orders: dedupe + map ship_mode casing explicitly ('same day' -> 'Same Day')
DROP TABLE IF EXISTS orders;
CREATE TABLE orders AS
SELECT DISTINCT order_id, order_date, customer_id,
       CASE LOWER(ship_mode) WHEN 'standard' THEN 'Standard'
                             WHEN 'express'  THEN 'Express'
                             WHEN 'same day' THEN 'Same Day' END AS ship_mode,
       sales_channel
FROM orders_raw;

-- Validation after cleaning
SELECT (SELECT COUNT(*) FROM customers) AS customers_clean,
       (SELECT COUNT(DISTINCT customer_id) FROM customers) AS distinct_customers,
       (SELECT COUNT(*) FROM orders) AS orders_clean,
       (SELECT COUNT(*) FROM orders WHERE ship_mode IS NULL) AS unmapped_ship_mode,
       (SELECT COUNT(*) FROM order_items oi LEFT JOIN orders o USING (order_id) WHERE o.order_id IS NULL) AS orphan_items;

-- Analysis view: one row per order line with business metrics
-- Business rule: a returned line earns no revenue and costs shipping both ways.
DROP VIEW IF EXISTS v_sales;
CREATE VIEW v_sales AS
SELECT oi.order_id, oi.line_no, o.order_date,
       YEAR(o.order_date)                         AS order_year,
       DATE_FORMAT(o.order_date, '%Y-%m')         AS order_month,
       o.customer_id, c.region, c.segment, c.acquisition_channel,
       o.ship_mode, o.sales_channel,
       p.product_id, p.product_name, p.category, p.sub_category,
       oi.quantity, oi.unit_price, oi.discount_pct,
       CASE WHEN oi.discount_pct = 0     THEN '0%'
            WHEN oi.discount_pct <= 0.15 THEN '1-15%'
            WHEN oi.discount_pct <  0.25 THEN '16-24%'
            ELSE '25%+' END                       AS discount_band,
       oi.quantity * oi.unit_price                AS gross_sales,
       CASE WHEN r.order_id IS NULL THEN 0 ELSE 1 END AS is_returned,
       CASE WHEN r.order_id IS NULL
            THEN oi.quantity * oi.unit_price * (1 - oi.discount_pct) ELSE 0 END AS net_sales,
       CASE WHEN r.order_id IS NULL
            THEN oi.quantity * oi.unit_price * (1 - oi.discount_pct)
                 - oi.quantity * p.unit_cost - oi.shipping_cost
            ELSE -2 * oi.shipping_cost END        AS profit
FROM order_items oi
JOIN orders    o ON o.order_id   = oi.order_id
JOIN customers c ON c.customer_id = o.customer_id
JOIN products  p ON p.product_id  = oi.product_id
LEFT JOIN returns r ON r.order_id = oi.order_id AND r.line_no = oi.line_no;
