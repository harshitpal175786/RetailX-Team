CREATE TABLE rx_stage (
 batch_id VARCHAR2(64), dataset VARCHAR2(64), file_id VARCHAR2(64), row_no INTEGER,
 business_id VARCHAR2(128), store_id VARCHAR2(128), customer_id VARCHAR2(128),
 product_id VARCHAR2(128), supplier_id VARCHAR2(128), label VARCHAR2(300), city VARCHAR2(100),
 category VARCHAR2(100), occurred_at DATE, qty NUMBER, price NUMBER, discount_rate NUMBER,
 gross NUMBER, net NUMBER, payment VARCHAR2(40), channel VARCHAR2(40),
 event_type VARCHAR2(64), device_type VARCHAR2(64), device_os VARCHAR2(64), campaign VARCHAR2(128),
 context_source VARCHAR2(128), fingerprint VARCHAR2(64), parse_error VARCHAR2(32),
 PRIMARY KEY(dataset,file_id,row_no),
 FOREIGN KEY(dataset,file_id,row_no) REFERENCES rx_raw(dataset,file_id,row_no)
);
CREATE INDEX rx_stage_batch ON rx_stage(batch_id,dataset);
