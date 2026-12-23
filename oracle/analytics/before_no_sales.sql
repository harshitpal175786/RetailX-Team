
-- 8. Distinguish missing deliveries from days with no accepted sales
SELECT s.store_id,d.date_key,CASE WHEN EXISTS(SELECT 1 FROM rx_files x WHERE x.filename='sales_'||rx_day_string(d.date_key)||'.csv' AND x.schema_ok=1)
 THEN 'NO_ACCEPTED_SALES' ELSE 'MISSING_FILE' END coverage
 FROM dim_store s CROSS JOIN dim_date d WHERE d.date_key>=s.opened AND NOT EXISTS
 (SELECT 1 FROM fact_sales f NOT INDEXED WHERE f.date_key=d.date_key AND f.store_id=s.store_id);
