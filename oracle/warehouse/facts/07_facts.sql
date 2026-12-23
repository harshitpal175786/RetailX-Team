INSERT INTO fact_sales
 SELECT a.business_id,a.batch_id,a.file_id,a.row_no,a.occurred_at,rx_date(rx_day_string(a.occurred_at),'day'),
 COALESCE(a.customer_id,'0'),a.store_id,p.product_key,a.qty,a.price,a.discount_rate,a.gross,a.net,a.channel,a.payment
 FROM rx_accepted a JOIN dim_product p ON p.product_id=a.product_id
 AND a.occurred_at>=p.valid_from AND a.occurred_at<p.valid_to
 WHERE a.batch_id=:batch AND a.dataset='sales';
INSERT INTO fact_inventory
 SELECT a.business_id,a.batch_id,a.file_id,a.row_no,a.occurred_at,a.store_id,p.product_key,a.event_type,a.qty
 FROM rx_accepted a JOIN dim_product p ON p.product_id=a.product_id
 AND a.occurred_at>=p.valid_from AND a.occurred_at<p.valid_to
 WHERE a.batch_id=:batch AND a.dataset='inventory_movements';
