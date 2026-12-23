-- Run once after capturing the before plan.
CREATE INDEX rx_fs_batch_ts_ix ON fact_sales(batch_id,transaction_ts);
