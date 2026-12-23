SELECT count(*) AS sales_count, coalesce(sum(net_amount),0) AS net_total
FROM retailx.sales_candidate WHERE batch_id = 'sample_v1';
