-- Run before 03_tune_index.sql. Estimated plan for one hour of sales.
EXPLAIN PLAN SET STATEMENT_ID='RX_BEFORE' FOR
SELECT SUM(net_amount) AS revenue
FROM fact_sales
WHERE batch_id='oct26_v1'
  AND TRUNC(CAST(transaction_ts AS DATE),'HH24')=DATE '2026-10-06'+12/24;
SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY(NULL,'RX_BEFORE','TYPICAL'));

SELECT SUM(net_amount) AS revenue_before
FROM fact_sales WHERE batch_id='oct26_v1'
  AND TRUNC(CAST(transaction_ts AS DATE),'HH24')=DATE '2026-10-06'+12/24;
