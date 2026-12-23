INSERT INTO rx_stage
SELECT batch_id,dataset,file_id,row_no,business_id,store_id,customer_id,product_id,supplier_id,
 label,city,category,rx_date(ts_text,dataset),rx_number(qty_text),rx_number(price_text),
 rx_number(discount_text),rx_number(gross_text),rx_number(net_text),
 payment,channel,event_type,device_type,device_os,campaign,context_source,fingerprint,parse_error
FROM rx_raw WHERE batch_id=:batch
