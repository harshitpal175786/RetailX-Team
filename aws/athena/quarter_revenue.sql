WITH sales AS (
 SELECT date_parse(CAST(date_key AS varchar),'%Y%m%d') AS sale_date,net_amount
 FROM retailx_analytics.candidate_sales WHERE batch_id='oct26_v1'
)
SELECT year(sale_date) AS sales_year,quarter(sale_date) AS sales_quarter,
       SUM(net_amount) AS net_revenue
FROM sales GROUP BY year(sale_date),quarter(sale_date)
ORDER BY sales_year,sales_quarter;
