-- Change the literal batch ID for the full run.
SELECT 'STAGING' AS source,COUNT(*) AS sales,NVL(SUM(net_amount),0) AS net
FROM retailx_stg_sales WHERE batch_id='oct26_v1'
UNION ALL
SELECT 'FACT',COUNT(*),NVL(SUM(net_amount),0)
FROM fact_sales WHERE batch_id='oct26_v1';

SELECT f.transaction_id,f.transaction_ts,p.product_id,p.category,p.list_price,
       p.valid_from,p.valid_to,f.net_amount,c.customer_key
FROM fact_sales f JOIN dim_product p ON p.product_key=f.product_key
JOIN dim_customer c ON c.customer_key=f.customer_key
WHERE f.batch_id='oct26_v1'
ORDER BY f.transaction_ts,f.transaction_id;

-- Both queries should return zero rows.
SELECT a.product_id,a.valid_from,b.valid_from AS overlapping_start
FROM dim_product a JOIN dim_product b ON a.product_id=b.product_id
 AND a.valid_from<b.valid_from AND b.valid_from<a.valid_to;

SELECT f.transaction_id FROM fact_sales f JOIN dim_product p ON p.product_key=f.product_key
WHERE f.batch_id='oct26_v1' AND
 (f.transaction_ts<CAST(p.valid_from AS TIMESTAMP) OR f.transaction_ts>=CAST(p.valid_to AS TIMESTAMP));
