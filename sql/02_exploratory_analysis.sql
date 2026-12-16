-- =====================================================================
-- 02 | EXPLORATORY ANALYSIS — "What happened?"
-- =====================================================================

-- Q1. Headline KPIs by year
SELECT order_year,
       COUNT(DISTINCT order_id)                          AS orders,
       COUNT(DISTINCT customer_id)                       AS customers,
       ROUND(SUM(net_sales), 0)                          AS revenue,
       ROUND(SUM(profit), 0)                             AS profit,
       ROUND(100.0 * SUM(profit) / SUM(net_sales), 1)    AS profit_margin_pct,
       ROUND(SUM(net_sales) / COUNT(DISTINCT order_id), 0) AS avg_order_value
FROM v_sales
GROUP BY order_year
ORDER BY order_year;

-- Q2. Monthly trend with MoM growth (LAG) and running total (window SUM)
WITH monthly AS (
    SELECT order_month, SUM(net_sales) AS revenue, SUM(profit) AS profit
    FROM v_sales GROUP BY order_month
)
SELECT order_month,
       ROUND(revenue, 0) AS revenue,
       ROUND(profit, 0)  AS profit,
       ROUND(100.0 * profit / revenue, 1) AS margin_pct,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY order_month))
             / LAG(revenue) OVER (ORDER BY order_month), 1) AS revenue_mom_pct,
       ROUND(SUM(profit) OVER (PARTITION BY SUBSTRING(order_month,1,4) ORDER BY order_month), 0) AS ytd_profit
FROM monthly
ORDER BY order_month;

-- Q3. Top 3 products by revenue in each category (DENSE_RANK)
WITH prod AS (
    SELECT category, product_name, SUM(net_sales) AS revenue, SUM(profit) AS profit
    FROM v_sales GROUP BY category, product_name
), ranked AS (
    SELECT *, DENSE_RANK() OVER (PARTITION BY category ORDER BY revenue DESC) AS rnk
    FROM prod
)
SELECT category, rnk, product_name, ROUND(revenue,0) AS revenue, ROUND(profit,0) AS profit
FROM ranked WHERE rnk <= 3
ORDER BY category, rnk;

-- Q4. Region performance year over year (conditional aggregation / pivot)
SELECT region,
       ROUND(SUM(CASE WHEN order_year = 2024 THEN net_sales END), 0) AS revenue_2024,
       ROUND(SUM(CASE WHEN order_year = 2025 THEN net_sales END), 0) AS revenue_2025,
       ROUND(SUM(CASE WHEN order_year = 2024 THEN profit END), 0)    AS profit_2024,
       ROUND(SUM(CASE WHEN order_year = 2025 THEN profit END), 0)    AS profit_2025,
       ROUND(100.0 * (SUM(CASE WHEN order_year = 2025 THEN profit END)
                    - SUM(CASE WHEN order_year = 2024 THEN profit END))
                    / SUM(CASE WHEN order_year = 2024 THEN profit END), 1) AS profit_change_pct
FROM v_sales
GROUP BY region
ORDER BY profit_change_pct;

-- Q5. Sales channel & ship mode mix
SELECT sales_channel, ship_mode,
       COUNT(DISTINCT order_id) AS orders,
       ROUND(SUM(net_sales),0)  AS revenue,
       ROUND(100.0 * SUM(profit) / SUM(net_sales), 1) AS margin_pct
FROM v_sales
GROUP BY sales_channel, ship_mode
ORDER BY revenue DESC;
