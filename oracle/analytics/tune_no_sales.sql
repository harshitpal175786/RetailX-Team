-- Run in a development Oracle worksheet after the full load.
-- Compare the access path for the anti-join in report 8 with the same keys.
EXPLAIN PLAN SET STATEMENT_ID='RX_BEFORE' FOR
SELECT s.store_id,d.date_key FROM dim_store s CROSS JOIN dim_date d
WHERE d.date_key>=s.opened AND NOT EXISTS
 (SELECT /*+ NO_INDEX(f rx_sales_daily) */ 1 FROM fact_sales f
  WHERE f.date_key=d.date_key AND f.store_id=s.store_id);
SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY(NULL,'RX_BEFORE','TYPICAL'));

EXPLAIN PLAN SET STATEMENT_ID='RX_AFTER' FOR
SELECT s.store_id,d.date_key FROM dim_store s CROSS JOIN dim_date d
WHERE d.date_key>=s.opened AND NOT EXISTS
 (SELECT 1 FROM fact_sales f WHERE f.date_key=d.date_key AND f.store_id=s.store_id);
SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY(NULL,'RX_AFTER','TYPICAL'));
