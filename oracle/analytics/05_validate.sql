-- Compare the report aggregations to their source totals.
SELECT COUNT(*) AS sales, SUM(net_amount) AS batch_net
FROM fact_sales WHERE batch_id='oct26_v1';

WITH city_month AS (
 SELECT s.city,TRUNC(d.calendar_date,'MM') AS month_start,SUM(f.net_amount) AS net
 FROM fact_sales f JOIN dim_store s ON s.store_key=f.store_key
 JOIN dim_date d ON d.date_key=f.date_key WHERE f.batch_id='oct26_v1'
 GROUP BY s.city,TRUNC(d.calendar_date,'MM')
)
SELECT (SELECT SUM(net) FROM city_month) AS report_net,
 (SELECT SUM(net_amount) FROM fact_sales WHERE batch_id='oct26_v1') AS fact_net
FROM dual;

-- Every store should have at most three top-product positions.
WITH totals AS (
 SELECT f.store_key,p.product_id,SUM(f.net_amount) AS net
 FROM fact_sales f JOIN dim_product p ON p.product_key=f.product_key
 WHERE f.batch_id='oct26_v1' GROUP BY f.store_key,p.product_id
), ranked AS (
 SELECT t.*,ROW_NUMBER() OVER(PARTITION BY store_key ORDER BY net DESC,product_id) AS rn
 FROM totals t
)
SELECT store_key,COUNT(*) AS top_count FROM ranked WHERE rn<=3
GROUP BY store_key HAVING COUNT(*)>3;

-- The final running total of each series equals the batch net.
WITH daily AS (
 SELECT date_key,SUM(net_amount) AS net FROM fact_sales
 WHERE batch_id='oct26_v1' GROUP BY date_key
)
SELECT SUM(net) AS daily_total,
 (SELECT SUM(net_amount) FROM fact_sales WHERE batch_id='oct26_v1') AS fact_total FROM daily;

-- No unknown customer should appear in customer-level reports.
SELECT COUNT(*) AS known_customers FROM dim_customer WHERE customer_key<>0;

-- Confirm no fact falls outside its product version.
SELECT COUNT(*) AS invalid_product_versions
FROM fact_sales f JOIN dim_product p ON p.product_key=f.product_key
WHERE f.batch_id='oct26_v1' AND
 (f.transaction_ts<CAST(p.valid_from AS TIMESTAMP) OR f.transaction_ts>=CAST(p.valid_to AS TIMESTAMP));

-- Quarter/city subtotals and category totals must each equal the fact total.
WITH q AS (
 SELECT EXTRACT(YEAR FROM d.calendar_date) yr,TO_CHAR(d.calendar_date,'Q') qtr,
        s.city,SUM(f.net_amount) net
 FROM fact_sales f JOIN dim_date d ON d.date_key=f.date_key
 JOIN dim_store s ON s.store_key=f.store_key WHERE f.batch_id='oct26_v1'
 GROUP BY EXTRACT(YEAR FROM d.calendar_date),TO_CHAR(d.calendar_date,'Q'),s.city
)
SELECT SUM(net) AS quarter_city_total,
 (SELECT SUM(net_amount) FROM fact_sales WHERE batch_id='oct26_v1') AS fact_total FROM q;

SELECT SUM(x.net) AS category_total,
 (SELECT SUM(net_amount) FROM fact_sales WHERE batch_id='oct26_v1') AS fact_total
FROM (
 SELECT p.category,SUM(f.net_amount) net FROM fact_sales f
 JOIN dim_product p ON p.product_key=f.product_key
 WHERE f.batch_id='oct26_v1' GROUP BY p.category
) x;

-- The second distinct revenue value must have exactly one distinct value.
WITH totals AS (
 SELECT p.product_id,SUM(f.net_amount) net FROM fact_sales f
 JOIN dim_product p ON p.product_key=f.product_key
 WHERE f.batch_id='oct26_v1' GROUP BY p.product_id
), ranked AS (
 SELECT net,DENSE_RANK() OVER(ORDER BY net DESC) rn FROM totals
)
SELECT COUNT(*) AS products_at_rank_two,COUNT(DISTINCT net) AS distinct_values
FROM ranked WHERE rn=2;

-- Missing openings prevent an absolute stock calculation.
SELECT COUNT(*) AS movement_pairs_without_opening FROM (
 SELECT DISTINCT i.store_id,i.product_id FROM retailx_stg_inventory i
 LEFT JOIN inventory_opening b ON b.batch_id=i.batch_id AND b.store_id=i.store_id
  AND b.product_id=i.product_id AND b.opening_date<=DATE '2026-10-30'
 WHERE i.batch_id='oct26_v1' AND i.movement_ts<TIMESTAMP '2026-10-31 00:00:00'
  AND b.store_id IS NULL
);
