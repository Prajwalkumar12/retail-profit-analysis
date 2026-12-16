-- =====================================================================
-- 03 | ROOT-CAUSE ANALYSIS — "Why did profit fall while revenue grew?"
-- =====================================================================

-- R1. Which categories drove the profit decline? (contribution to the total change)
WITH cat AS (
    SELECT category,
           SUM(CASE WHEN order_year = 2024 THEN profit ELSE 0 END) AS p24,
           SUM(CASE WHEN order_year = 2025 THEN profit ELSE 0 END) AS p25,
           SUM(CASE WHEN order_year = 2024 THEN net_sales ELSE 0 END) AS r24,
           SUM(CASE WHEN order_year = 2025 THEN net_sales ELSE 0 END) AS r25
    FROM v_sales GROUP BY category
)
SELECT category,
       ROUND(100.0 * (r25 - r24) / r24, 1)  AS revenue_growth_pct,
       ROUND(100.0 * p24 / r24, 1)          AS margin_2024_pct,
       ROUND(100.0 * p25 / r25, 1)          AS margin_2025_pct,
       ROUND(p25 - p24, 0)                  AS profit_change,
       ROUND(100.0 * (p25 - p24) / SUM(p25 - p24) OVER (), 1) AS share_of_total_change_pct
FROM cat
ORDER BY profit_change;

-- R2. Discount band economics: the deeper the discount, the worse the margin AND returns
SELECT discount_band,
       COUNT(*)                                        AS order_lines,
       ROUND(SUM(net_sales), 0)                        AS revenue,
       ROUND(SUM(profit), 0)                           AS profit,
       ROUND(100.0 * SUM(profit) / SUM(net_sales), 1)  AS margin_pct,
       ROUND(100.0 * AVG(is_returned), 1)              AS return_rate_pct
FROM v_sales
GROUP BY discount_band
ORDER BY discount_band;

-- R3. How much of 2025 revenue came from 25%+ discounts, by category?
SELECT category,
       ROUND(100.0 * SUM(CASE WHEN discount_band = '25%+' THEN net_sales ELSE 0 END) / SUM(net_sales), 1) AS deep_discount_rev_share_pct,
       ROUND(SUM(CASE WHEN discount_band = '25%+' THEN profit ELSE 0 END), 0) AS profit_from_deep_discounts
FROM v_sales
WHERE order_year = 2025
GROUP BY category
ORDER BY deep_discount_rev_share_pct DESC;

-- R4. Where was the Mega Sale pushed hardest? Region x deep-discount share (2025)
SELECT region,
       ROUND(100.0 * SUM(CASE WHEN discount_band = '25%+' THEN 1 ELSE 0 END) / COUNT(*), 1) AS deep_discount_line_share_pct,
       ROUND(SUM(CASE WHEN discount_band = '25%+' THEN profit ELSE 0 END), 0) AS deep_discount_profit,
       ROUND(100.0 * SUM(profit) / SUM(net_sales), 1) AS margin_2025_pct
FROM v_sales
WHERE order_year = 2025
GROUP BY region
ORDER BY deep_discount_line_share_pct DESC;

-- R5. Return rate by category and top return reason
WITH ret AS (
    SELECT v.category, r.return_reason, COUNT(*) AS n,
           ROW_NUMBER() OVER (PARTITION BY v.category ORDER BY COUNT(*) DESC) AS rn
    FROM v_sales v
    JOIN returns r ON r.order_id = v.order_id AND r.line_no = v.line_no
    GROUP BY v.category, r.return_reason
)
SELECT v.category,
       ROUND(100.0 * AVG(v.is_returned), 1) AS return_rate_pct,
       ROUND(SUM(CASE WHEN v.is_returned = 1 THEN v.profit ELSE 0 END), 0) AS cost_of_returns,
       MAX(CASE WHEN ret.rn = 1 THEN ret.return_reason END) AS top_return_reason
FROM v_sales v
LEFT JOIN ret ON ret.category = v.category AND ret.rn = 1
GROUP BY v.category
ORDER BY return_rate_pct DESC;

-- R6. Customer quality by acquisition channel: do discount-acquired customers come back?
WITH cust AS (
    SELECT customer_id, acquisition_channel,
           COUNT(DISTINCT order_id) AS orders,
           SUM(profit)              AS lifetime_profit
    FROM v_sales
    GROUP BY customer_id, acquisition_channel
)
SELECT acquisition_channel,
       COUNT(*)                                                   AS customers,
       ROUND(100.0 * SUM(CASE WHEN orders > 1 THEN 1 ELSE 0 END) / COUNT(*), 1) AS repeat_rate_pct,
       ROUND(AVG(orders), 2)                                      AS avg_orders_per_customer,
       ROUND(AVG(lifetime_profit), 0)                             AS avg_lifetime_profit
FROM cust
GROUP BY acquisition_channel
ORDER BY repeat_rate_pct;

-- R7. Loss-making products in 2025 (HAVING)
SELECT product_id, product_name, category,
       ROUND(AVG(discount_pct) * 100, 1) AS avg_discount_pct,
       ROUND(SUM(net_sales), 0) AS revenue,
       ROUND(SUM(profit), 0)    AS profit
FROM v_sales
WHERE order_year = 2025
GROUP BY product_id, product_name, category
HAVING SUM(profit) < 0
ORDER BY profit
LIMIT 10;

-- R8. What-if: cap every discount at 15% in 2025.
-- Assumption: lines that had >15% discount lose 30% of their volume (price-sensitive buyers)
-- and their return rate falls to the normal level; profit per surviving line is recalculated.
WITH base AS (
    SELECT v.*, p.unit_cost, oi.shipping_cost
    FROM v_sales v
    JOIN products p     ON p.product_id = v.product_id
    JOIN order_items oi ON oi.order_id = v.order_id AND oi.line_no = v.line_no
    WHERE v.order_year = 2025
), scenario AS (
    SELECT CASE WHEN discount_pct <= 0.15 THEN profit
                ELSE 0.70 * (quantity * unit_price * (1 - 0.15) - quantity * unit_cost - shipping_cost) * (1 - 0.07)
                     + 0.70 * 0.07 * (-2 * shipping_cost)
           END AS scenario_profit,
           CASE WHEN discount_pct <= 0.15 THEN net_sales
                ELSE 0.70 * quantity * unit_price * (1 - 0.15) * (1 - 0.07) END AS scenario_revenue,
           profit, net_sales
    FROM base
)
SELECT ROUND(SUM(net_sales), 0)        AS actual_revenue_2025,
       ROUND(SUM(scenario_revenue), 0) AS scenario_revenue_2025,
       ROUND(SUM(profit), 0)           AS actual_profit_2025,
       ROUND(SUM(scenario_profit), 0)  AS scenario_profit_2025,
       ROUND(SUM(scenario_profit) - SUM(profit), 0) AS profit_uplift
FROM scenario;
