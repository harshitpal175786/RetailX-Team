-- 1. Revenue by store city and month
SELECT s.city,d.month_key,ROUND(SUM(f.net_amount),2) revenue FROM fact_sales f
JOIN dim_store s ON s.store_id=f.store_id JOIN dim_date d ON d.date_key=f.date_key
GROUP BY s.city,d.month_key ORDER BY s.city,d.month_key;
-- 2. Three products per store across all product versions
WITH sums AS (SELECT f.store_id,p.product_id,ROUND(SUM(net_amount),2) revenue FROM fact_sales f
 JOIN dim_product p ON p.product_key=f.product_key GROUP BY f.store_id,p.product_id),
ranks AS (SELECT sums.*,ROW_NUMBER() OVER(PARTITION BY store_id ORDER BY revenue DESC,product_id) pos FROM sums)
SELECT * FROM ranks WHERE pos<=3 ORDER BY store_id,pos;
-- 3. Daily trend with month-to-date totals
WITH daily AS (SELECT d.month_key,d.date_key,ROUND(SUM(f.net_amount),2) revenue FROM dim_date d
 LEFT JOIN fact_sales f ON d.date_key=f.date_key GROUP BY d.month_key,d.date_key)
SELECT daily.*,ROUND(SUM(revenue) OVER(PARTITION BY month_key ORDER BY date_key),2) running_total FROM daily ORDER BY date_key;
-- 4. Above average among purchasing customers in their home city
WITH spend AS (SELECT c.city,c.customer_key,ROUND(SUM(net_amount),2) amount FROM dim_customer c
 JOIN fact_sales f ON c.customer_key=f.customer_key WHERE c.customer_key<>'0' GROUP BY c.city,c.customer_key),
compared AS (SELECT spend.*,AVG(amount) OVER(PARTITION BY city) city_avg FROM spend)
SELECT * FROM compared WHERE amount>city_avg;
-- 5. Frequent customers
SELECT customer_key,COUNT(*) bills FROM fact_sales WHERE customer_key<>'0'
 GROUP BY customer_key HAVING COUNT(*)>5;
-- 6. Quarter, city and total
WITH grouped AS (SELECT quarter_key,city,ROUND(SUM(net_amount),2) revenue FROM fact_sales f
 JOIN dim_date d ON f.date_key=d.date_key JOIN dim_store s ON f.store_id=s.store_id GROUP BY quarter_key,city)
SELECT * FROM grouped UNION ALL SELECT quarter_key,'ALL',ROUND(SUM(revenue),2) FROM grouped GROUP BY quarter_key
 UNION ALL SELECT 'ALL','ALL',ROUND(SUM(revenue),2) FROM grouped;
-- 7. October cities
SELECT p.category,
 ROUND(SUM(CASE WHEN city='Delhi' THEN net_amount ELSE 0 END),2) Delhi,
 ROUND(SUM(CASE WHEN city='Noida' THEN net_amount ELSE 0 END),2) Noida,
 ROUND(SUM(CASE WHEN city='Kanpur' THEN net_amount ELSE 0 END),2) Kanpur,
 ROUND(SUM(CASE WHEN city='Lucknow' THEN net_amount ELSE 0 END),2) Lucknow,
 ROUND(SUM(CASE WHEN city='Jaipur' THEN net_amount ELSE 0 END),2) Jaipur,
 ROUND(SUM(CASE WHEN city='Varanasi' THEN net_amount ELSE 0 END),2) Varanasi,
 ROUND(SUM(CASE WHEN city='Pune' THEN net_amount ELSE 0 END),2) Pune
 FROM fact_sales f JOIN dim_product p ON p.product_key=f.product_key JOIN dim_store s ON s.store_id=f.store_id GROUP BY p.category;
-- 8. Distinguish missing deliveries from days with no accepted sales
SELECT s.store_id,d.date_key,CASE WHEN EXISTS(SELECT 1 FROM rx_files x WHERE x.filename='sales_'||rx_day_string(d.date_key)||'.csv' AND x.schema_ok=1)
 THEN 'NO_ACCEPTED_SALES' ELSE 'MISSING_FILE' END coverage
 FROM dim_store s CROSS JOIN dim_date d WHERE d.date_key>=s.opened AND NOT EXISTS
 (SELECT 1 FROM fact_sales f WHERE f.date_key=d.date_key AND f.store_id=s.store_id);
-- 9. Net change assuming zero opening balance
SELECT f.store_id,p.product_id,SUM(quantity_delta) net_change,CASE WHEN SUM(quantity_delta)<0 THEN 1 ELSE 0 END negative_stock
 FROM fact_inventory f JOIN dim_product p ON p.product_key=f.product_key GROUP BY f.store_id,p.product_id;
-- 10. All ties for second place
WITH sums AS (SELECT p.product_id,ROUND(SUM(net_amount),2) revenue FROM fact_sales f
 JOIN dim_product p ON f.product_key=p.product_key GROUP BY p.product_id),
ranked AS (SELECT sums.*,DENSE_RANK() OVER(ORDER BY revenue DESC) pos FROM sums)
SELECT * FROM ranked WHERE pos=2;
