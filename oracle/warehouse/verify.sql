-- Every product starts at the baseline and has exactly one continuous timeline.
WITH versions AS (
 SELECT product_id,valid_from,valid_to,
 ROW_NUMBER() OVER(PARTITION BY product_id ORDER BY valid_from) AS seq,
 LEAD(valid_from) OVER(PARTITION BY product_id ORDER BY valid_from) AS next_start
 FROM dim_product
)
SELECT COUNT(*) FROM versions
 WHERE (seq=1 AND valid_from<>rx_date('1900-01-01','day'))
 OR valid_to<>COALESCE(next_start,rx_date('9999-12-31','day'));

-- Verify original and changed attributes independently against the two sources.
SELECT COUNT(*) FROM rx_accepted a LEFT JOIN dim_product p
 ON p.product_id=a.product_id AND p.valid_from=CASE WHEN a.dataset='products'
 THEN rx_date('1900-01-01','day') ELSE a.occurred_at END
 WHERE a.batch_id=:batch AND a.dataset IN ('products','product_updates') AND
 (p.product_key IS NULL OR a.category<>p.category OR a.price<>p.list_price OR a.supplier_id<>p.supplier_id);

-- Compare each accepted sale, catching offsetting errors hidden by a matching sum.
SELECT COUNT(*) FROM rx_accepted a LEFT JOIN fact_sales f ON f.transaction_id=a.business_id
 LEFT JOIN dim_product p ON p.product_key=f.product_key
 WHERE a.batch_id=:batch AND a.dataset='sales' AND
 (f.transaction_id IS NULL OR f.batch_id<>a.batch_id OR f.file_id<>a.file_id OR f.row_no<>a.row_no
 OR p.product_key IS NULL OR p.product_id<>a.product_id
 OR a.occurred_at<p.valid_from OR a.occurred_at>=p.valid_to
 OR f.sold_at<>a.occurred_at OR rx_day_string(f.date_key)<>rx_day_string(a.occurred_at)
 OR f.customer_key<>COALESCE(a.customer_id,'0') OR a.store_id<>f.store_id
 OR f.channel<>a.channel OR f.payment<>a.payment OR f.qty<>a.qty OR f.unit_price<>a.price
 OR f.discount_rate<>a.discount_rate OR f.gross_amount<>a.gross OR f.net_amount<>a.net);

-- Inventory uses the product version valid when the movement happened.
SELECT COUNT(*) FROM rx_accepted a LEFT JOIN fact_inventory f ON f.movement_id=a.business_id
 LEFT JOIN dim_product p ON p.product_key=f.product_key
 WHERE a.batch_id=:batch AND a.dataset='inventory_movements' AND
 (f.movement_id IS NULL OR p.product_key IS NULL OR a.product_id<>p.product_id
 OR f.date_key<>a.occurred_at OR a.occurred_at<p.valid_from OR a.occurred_at>=p.valid_to
 OR f.store_id<>a.store_id OR f.quantity_delta<>a.qty);

-- Customer and calendar keys are shared by sales and activity.
SELECT COUNT(*) FROM rx_accepted a LEFT JOIN fact_activity f ON f.event_id=a.business_id
 WHERE a.batch_id=:batch AND a.dataset='customer_activity' AND
 (f.event_id IS NULL OR f.customer_key<>COALESCE(a.customer_id,'0')
 OR f.event_ts<>a.occurred_at OR rx_day_string(f.date_key)<>rx_day_string(a.occurred_at));
