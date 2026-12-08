-- 1. Revenue by location and month (Celestial Coffee Bar)
SELECT location,
       date_trunc('month', sales_date) AS month,
       SUM(gross_revenue) AS revenue
FROM daily_sales
WHERE source = 'celestial_coffee'
GROUP BY 1, 2
ORDER BY 2, 1;

-- 2. Top 10 products by revenue
SELECT product_name,
       ROUND(SUM(line_revenue), 2) AS revenue
FROM sales_lines
WHERE source = 'celestial_coffee' AND NOT is_return
GROUP BY 1
ORDER BY 2 DESC
LIMIT 10;

-- 3. Orders by hour of the day
SELECT EXTRACT(hour FROM order_ts) AS hour,
       COUNT(DISTINCT order_id) AS orders
FROM sales_lines
WHERE source = 'celestial_coffee' AND NOT is_return
GROUP BY 1
ORDER BY 1;

-- 4. Riverside around August 2025: look for missing dates
SELECT sales_date, orders
FROM daily_sales
WHERE location = 'Riverside'
  AND sales_date BETWEEN '2025-07-28' AND '2025-08-17'
ORDER BY 1;