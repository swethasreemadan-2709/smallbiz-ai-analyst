-- 1. Top 5 countries by revenue (GBP)
SELECT location AS country,
       ROUND(SUM(line_revenue), 2) AS revenue_gbp,
       COUNT(DISTINCT order_id)    AS orders
FROM sales_lines
WHERE source = 'online_retail_ii' AND NOT is_return
GROUP BY location
ORDER BY revenue_gbp DESC
LIMIT 5;

-- 2. Monthly revenue in 2010 (GBP)
SELECT date_trunc('month', sales_date) AS month,
       SUM(gross_revenue)              AS revenue_gbp,
       SUM(orders)                     AS orders
FROM daily_sales
WHERE source = 'online_retail_ii' AND year(sales_date) = 2010
GROUP BY 1
ORDER BY 1;

-- 3. Countries with the highest share of returns (at least 50,000 GBP in sales)
SELECT location AS country,
       ROUND(SUM(CASE WHEN NOT is_return THEN line_revenue ELSE 0 END), 2) AS sales_gbp,
       ROUND(-SUM(CASE WHEN is_return THEN line_revenue ELSE 0 END), 2)    AS returns_gbp,
       ROUND(100.0 * -SUM(CASE WHEN is_return THEN line_revenue ELSE 0 END)
             / SUM(CASE WHEN NOT is_return THEN line_revenue ELSE 0 END), 1) AS return_pct
FROM sales_lines
WHERE source = 'online_retail_ii'
GROUP BY location
HAVING SUM(CASE WHEN NOT is_return THEN line_revenue ELSE 0 END) >= 50000
ORDER BY return_pct DESC
LIMIT 10;

-- 4. Spain: which customers made the returns?
SELECT customer_id,
       COUNT(DISTINCT order_id)              AS return_orders,
       ROUND(-SUM(line_revenue), 2)          AS returns_gbp
FROM sales_lines
WHERE source = 'online_retail_ii' AND location = 'Spain' AND is_return
GROUP BY customer_id
ORDER BY returns_gbp DESC
LIMIT 5;