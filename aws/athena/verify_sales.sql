SELECT COUNT(*) AS sales_count,
       COALESCE(SUM(net_amount), CAST(0 AS decimal(16,2))) AS net_revenue
FROM retailx_analytics.candidate_sales WHERE batch_id='oct26_v1';
