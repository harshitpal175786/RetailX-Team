-- Oracle 19c+. Run in the warehouse schema. Change batch_id literals as needed.
-- City in store reports means the store's city. All dates are India local.

-- 1. Revenue by store city and calendar month.
SELECT s.city,TRUNC(d.calendar_date,'MM') AS month_start,SUM(f.net_amount) AS net_revenue
FROM fact_sales f JOIN dim_store s ON s.store_key=f.store_key
JOIN dim_date d ON d.date_key=f.date_key
WHERE f.batch_id='oct26_v1'
GROUP BY s.city,TRUNC(d.calendar_date,'MM')
ORDER BY month_start,s.city;

-- 2. Three products per store. Ties break by product ID.
WITH totals AS (
 SELECT f.store_key,p.product_id,SUM(f.net_amount) AS net_revenue
 FROM fact_sales f JOIN dim_product p ON p.product_key=f.product_key
 WHERE f.batch_id='oct26_v1' GROUP BY f.store_key,p.product_id
), ranked AS (
 SELECT t.*,ROW_NUMBER() OVER
   (PARTITION BY store_key ORDER BY net_revenue DESC,product_id) AS position_no
 FROM totals t
)
SELECT s.store_id,r.product_id,r.net_revenue,r.position_no
FROM ranked r JOIN dim_store s ON s.store_key=r.store_key
WHERE r.position_no<=3 ORDER BY s.store_id,r.position_no;

-- 3. Daily and monthly trends with running totals within each series.
WITH daily AS (
 SELECT d.calendar_date AS period_start,SUM(f.net_amount) AS revenue
 FROM fact_sales f JOIN dim_date d ON d.date_key=f.date_key
 WHERE f.batch_id='oct26_v1' GROUP BY d.calendar_date
), periods AS (
 SELECT 'DAY' AS period_type,period_start,revenue FROM daily
 UNION ALL
 SELECT 'MONTH',TRUNC(period_start,'MM'),SUM(revenue) FROM daily
 GROUP BY TRUNC(period_start,'MM')
)
SELECT period_type,period_start,revenue,
 SUM(revenue) OVER (PARTITION BY period_type ORDER BY period_start
 ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_revenue
FROM periods ORDER BY period_type,period_start;

-- 4. Customers above their home city's mean customer spend.
WITH spend AS (
 SELECT c.customer_key,c.customer_id,c.city,SUM(f.net_amount) AS spend
 FROM fact_sales f JOIN dim_customer c ON c.customer_key=f.customer_key
 WHERE f.batch_id='oct26_v1' AND c.customer_key<>0 AND c.city IS NOT NULL
 GROUP BY c.customer_key,c.customer_id,c.city
), compared AS (
 SELECT s.*,AVG(spend) OVER (PARTITION BY city) AS city_avg FROM spend s
)
SELECT customer_id,city,spend,city_avg FROM compared
WHERE spend>city_avg ORDER BY city,spend DESC,customer_id;

-- 5. Repeat customers with more than five distinct bills.
SELECT c.customer_id,COUNT(DISTINCT f.transaction_id) AS bills,SUM(f.net_amount) AS net_spend
FROM fact_sales f JOIN dim_customer c ON c.customer_key=f.customer_key
WHERE f.batch_id='oct26_v1' AND c.customer_key<>0
GROUP BY c.customer_id HAVING COUNT(DISTINCT f.transaction_id)>5
ORDER BY bills DESC,c.customer_id;

-- 6. Quarter/city detail, quarter subtotal and overall total.
WITH sales AS (
 SELECT EXTRACT(YEAR FROM d.calendar_date) AS yr,
        TO_NUMBER(TO_CHAR(d.calendar_date,'Q')) AS qtr,s.city,f.net_amount
 FROM fact_sales f JOIN dim_date d ON d.date_key=f.date_key
 JOIN dim_store s ON s.store_key=f.store_key WHERE f.batch_id='oct26_v1'
), totals AS (
 SELECT yr,qtr,city,GROUPING(yr) AS grand_flag,GROUPING(city) AS city_flag,
        SUM(net_amount) AS net_revenue
 FROM sales GROUP BY GROUPING SETS ((yr,qtr,city),(yr,qtr),())
)
SELECT yr,qtr,CASE WHEN city_flag=1 THEN 'ALL CITIES' ELSE NVL(city,'Unknown') END AS city,
 CASE WHEN grand_flag=1 THEN 'GRAND TOTAL'
      WHEN city_flag=1 THEN 'QUARTER TOTAL' ELSE 'CITY' END AS level_name,
 net_revenue
FROM totals
ORDER BY grand_flag,yr,qtr,city_flag,city;

-- 7. Category revenue pivoted by the six cities in the source store master.
SELECT * FROM (
 SELECT p.category,s.city,f.net_amount
 FROM fact_sales f JOIN dim_product p ON p.product_key=f.product_key
 JOIN dim_store s ON s.store_key=f.store_key WHERE f.batch_id='oct26_v1'
) PIVOT (SUM(net_amount) FOR city IN
 ('Delhi' AS delhi,'Jaipur' AS jaipur,'Kanpur' AS kanpur,
  'Lucknow' AS lucknow,'Noida' AS noida,'Varanasi' AS varanasi))
ORDER BY category;

-- 8. Store/date gaps over the supplied inclusive calendar range.
WITH bounds AS (SELECT DATE '2026-10-01' AS first_day, DATE '2026-10-30' AS last_day FROM dual),
 calendar AS (
 SELECT first_day+LEVEL-1 AS dt FROM bounds
 CONNECT BY LEVEL<=last_day-first_day+1
 ), sold AS (
 SELECT DISTINCT f.store_key,d.calendar_date AS dt FROM fact_sales f
 JOIN dim_date d ON d.date_key=f.date_key WHERE f.batch_id='oct26_v1'
)
SELECT s.store_id,c.dt FROM dim_store s CROSS JOIN calendar c
LEFT JOIN sold x ON x.store_key=s.store_key AND x.dt=c.dt
WHERE s.store_key<>0 AND s.open_date<=c.dt AND x.store_key IS NULL
 AND EXISTS (SELECT 1 FROM retailx_stg_stores bs
             WHERE bs.batch_id='oct26_v1' AND bs.store_id=s.store_id)
ORDER BY s.store_id,c.dt;

-- 9. On-hand as of the end of the chosen day. Missing opening balances stay NULL.
-- Negative on_hand is an exception. net_movement alone is not an on-hand balance.
WITH cfg AS (SELECT 'oct26_v1' AS batch_id,DATE '2026-10-30' AS as_of_date FROM dual),
 pairs AS (
 SELECT i.store_id,i.product_id FROM retailx_stg_inventory i CROSS JOIN cfg c
 WHERE i.batch_id=c.batch_id AND i.movement_ts<CAST(c.as_of_date+1 AS TIMESTAMP)
 UNION
 SELECT b.store_id,b.product_id FROM inventory_opening b CROSS JOIN cfg c
 WHERE b.batch_id=c.batch_id AND b.opening_date<=c.as_of_date
 ), balances AS (
 SELECT p.store_id,p.product_id,b.opening_qty,b.opening_date,
 NVL(SUM(CASE WHEN i.movement_ts>=CAST(b.opening_date AS TIMESTAMP)
              THEN i.quantity_delta END),0) AS movement_since_open
 FROM pairs p CROSS JOIN cfg c
 LEFT JOIN inventory_opening b ON b.batch_id=c.batch_id AND b.store_id=p.store_id
  AND b.product_id=p.product_id AND b.opening_date<=c.as_of_date
 LEFT JOIN retailx_stg_inventory i ON i.batch_id=c.batch_id AND i.store_id=p.store_id
  AND i.product_id=p.product_id AND i.movement_ts<CAST(c.as_of_date+1 AS TIMESTAMP)
 GROUP BY p.store_id,p.product_id,b.opening_qty,b.opening_date
)
SELECT store_id,product_id,opening_qty,
 CASE WHEN opening_qty IS NOT NULL THEN movement_since_open END AS movement_since_open,
 opening_qty+movement_since_open AS on_hand,
 CASE WHEN opening_qty IS NULL THEN 'OPENING REQUIRED'
      WHEN opening_qty+movement_since_open<0 THEN 'NEGATIVE' ELSE 'OK' END AS stock_status
FROM balances ORDER BY store_id,product_id;

-- 10. Second distinct highest product revenue, including ties.
WITH totals AS (
 SELECT p.product_id,SUM(f.net_amount) AS net_revenue FROM fact_sales f
 JOIN dim_product p ON p.product_key=f.product_key
 WHERE f.batch_id='oct26_v1' GROUP BY p.product_id
), ranked AS (
 SELECT t.*,DENSE_RANK() OVER (ORDER BY net_revenue DESC) AS revenue_rank FROM totals t
)
SELECT product_id,net_revenue FROM ranked WHERE revenue_rank=2 ORDER BY product_id;
