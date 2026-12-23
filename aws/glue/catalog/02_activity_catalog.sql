CREATE DATABASE IF NOT EXISTS retailx_analytics;
-- This table reads only accepted Glue output, never rejected payloads.
CREATE EXTERNAL TABLE IF NOT EXISTS retailx_analytics.curated_activity (
  file_id string, source_uri string, row_hash string, raw_line string,
  event_id string, event_ts_text string, customer_id string, event_type string,
  device_type string, device_os string, campaign string, context_source string,
  event_ts timestamp
) PARTITIONED BY (batch_id string)
STORED AS PARQUET LOCATION 's3://BUCKET/processed/customer_activity/';
-- ALTER TABLE retailx_analytics.curated_activity ADD IF NOT EXISTS
-- PARTITION (batch_id='oct26_v1')
-- LOCATION 's3://BUCKET/processed/customer_activity/batch_id=oct26_v1/accepted/';
