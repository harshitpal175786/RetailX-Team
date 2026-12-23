-- Run after 03_tune_index.sql. Compare with RX_BEFORE.
EXPLAIN PLAN SET STATEMENT_ID='RX_AFTER' FOR
SELECT SUM(net_amount) AS revenue
FROM fact_sales
WHERE batch_id='oct26_v1'
  AND transaction_ts>=TIMESTAMP '2026-10-06 12:00:00'
  AND transaction_ts< TIMESTAMP '2026-10-06 13:00:00';
SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY(NULL,'RX_AFTER','TYPICAL'));

SELECT SUM(net_amount) AS revenue_after
FROM fact_sales WHERE batch_id='oct26_v1'
  AND transaction_ts>=TIMESTAMP '2026-10-06 12:00:00'
  AND transaction_ts< TIMESTAMP '2026-10-06 13:00:00';
