INSERT INTO dim_supplier SELECT supplier_id,label,city FROM rx_accepted WHERE batch_id=:batch AND dataset='suppliers';
INSERT INTO dim_customer SELECT customer_id,label,city FROM rx_accepted WHERE batch_id=:batch AND dataset='customers';
INSERT INTO dim_store SELECT store_id,label,city,occurred_at FROM rx_accepted WHERE batch_id=:batch AND dataset='stores';
INSERT INTO dim_product
 SELECT product_id||'@base',product_id,label,category,price,supplier_id,
 rx_date('1900-01-01','day'),rx_date('9999-12-31','day')
 FROM rx_accepted WHERE batch_id=:batch AND dataset='products';
UPDATE dim_product SET valid_to=(
 SELECT MIN(u.occurred_at) FROM rx_accepted u WHERE u.dataset='product_updates' AND u.batch_id=:batch
 AND u.product_id=dim_product.product_id)
 WHERE valid_to=rx_date('9999-12-31','day') AND product_id IN
 (SELECT product_id FROM rx_accepted WHERE dataset='product_updates' AND batch_id=:batch);
INSERT INTO dim_product
 SELECT product_id||'@'||rx_day_string(occurred_at), product_id,label,category,price,supplier_id,
 occurred_at,rx_date('9999-12-31','day') FROM rx_accepted WHERE batch_id=:batch AND dataset='product_updates';
