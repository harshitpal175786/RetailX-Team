-- Replace BUCKET before deployment. Register one immutable partition per committed batch.
CREATE DATABASE IF NOT EXISTS retailx;
CREATE EXTERNAL TABLE IF NOT EXISTS retailx.sales_candidate (
  transaction_id string, net_amount decimal(18,2)
) PARTITIONED BY (batch_id string)
STORED AS PARQUET LOCATION 's3://BUCKET/processed/sales/';
MSCK REPAIR TABLE retailx.sales_candidate;
CREATE EXTERNAL TABLE IF NOT EXISTS retailx.approvals (batch_id string, verified boolean)
ROW FORMAT SERDE 'org.openx.data.jsonserde.JsonSerDe' LOCATION 's3://BUCKET/approved/';
CREATE OR REPLACE VIEW retailx.sales AS SELECT s.* FROM retailx.sales_candidate s
JOIN retailx.approvals a ON s.batch_id=a.batch_id WHERE a.verified=true;
