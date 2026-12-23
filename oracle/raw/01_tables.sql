CREATE TABLE rx_files (
 file_id VARCHAR2(64) NOT NULL, dataset VARCHAR2(64) NOT NULL, filename VARCHAR2(256) NOT NULL,
 batch_id VARCHAR2(64) NOT NULL, source_count INTEGER NOT NULL, schema_ok INTEGER NOT NULL,
 ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY (dataset,file_id)
);
CREATE TABLE rx_raw (
 batch_id VARCHAR2(64), dataset VARCHAR2(64), file_id VARCHAR2(64), row_no INTEGER,
 payload CLOB NOT NULL, parse_error VARCHAR2(32), business_id VARCHAR2(128),
 store_id VARCHAR2(128), customer_id VARCHAR2(128), product_id VARCHAR2(128), supplier_id VARCHAR2(128),
 label VARCHAR2(300), city VARCHAR2(100), category VARCHAR2(100), ts_text VARCHAR2(64),
 qty_text VARCHAR2(64), price_text VARCHAR2(64), discount_text VARCHAR2(64),
 gross_text VARCHAR2(64), net_text VARCHAR2(64), payment VARCHAR2(40), channel VARCHAR2(40),
 event_type VARCHAR2(64), device_type VARCHAR2(64), device_os VARCHAR2(64),
 campaign VARCHAR2(128), context_source VARCHAR2(128), fingerprint VARCHAR2(64),
 PRIMARY KEY(dataset,file_id,row_no), FOREIGN KEY(dataset,file_id) REFERENCES rx_files(dataset,file_id)
);
CREATE INDEX rx_raw_batch ON rx_raw(batch_id,dataset);
CREATE VIEW rx_landing AS
 SELECT f.filename,f.ingested_at,r.* FROM rx_files f JOIN rx_raw r
 ON f.dataset=r.dataset AND f.file_id=r.file_id AND f.batch_id=r.batch_id;
