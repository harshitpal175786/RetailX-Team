-- Run in Athena after replacing BUCKET.
CREATE DATABASE IF NOT EXISTS retailx_analytics;
CREATE EXTERNAL TABLE IF NOT EXISTS retailx_analytics.candidate_sales (
  transaction_id string, date_key bigint, store_key bigint,
  product_key bigint, net_amount decimal(16,2)
) PARTITIONED BY (batch_id string)
STORED AS PARQUET LOCATION 's3://BUCKET/curated/sales/';
-- Register after Oracle export:
-- ALTER TABLE retailx_analytics.candidate_sales ADD IF NOT EXISTS
-- PARTITION (batch_id='oct26_v1') LOCATION 's3://BUCKET/curated/sales/batch_id=oct26_v1/';
