CREATE TABLE retailx_stg_suppliers (
 raw_id NUMBER PRIMARY KEY, batch_id VARCHAR2(100) NOT NULL,
 file_id VARCHAR2(64) NOT NULL, row_no NUMBER NOT NULL,
 supplier_id VARCHAR2(20) NOT NULL, supplier_name VARCHAR2(200),
 supplier_city VARCHAR2(100), risk_tier VARCHAR2(30)
);
CREATE TABLE retailx_stg_stores (
 raw_id NUMBER PRIMARY KEY, batch_id VARCHAR2(100) NOT NULL,
 file_id VARCHAR2(64) NOT NULL, row_no NUMBER NOT NULL,
 store_id VARCHAR2(20) NOT NULL, store_name VARCHAR2(200),
 city VARCHAR2(100), region VARCHAR2(50), open_date DATE
);
CREATE TABLE retailx_stg_customers (
 raw_id NUMBER PRIMARY KEY, batch_id VARCHAR2(100) NOT NULL,
 file_id VARCHAR2(64) NOT NULL, row_no NUMBER NOT NULL,
 customer_id VARCHAR2(20) NOT NULL, customer_name VARCHAR2(200),
 city VARCHAR2(100), segment VARCHAR2(50), signup_date DATE, email VARCHAR2(255)
);
CREATE TABLE retailx_stg_products (
 raw_id NUMBER PRIMARY KEY, batch_id VARCHAR2(100) NOT NULL,
 file_id VARCHAR2(64) NOT NULL, row_no NUMBER NOT NULL,
 product_id VARCHAR2(20) NOT NULL, product_name VARCHAR2(200),
 category VARCHAR2(100), unit_cost NUMBER(14,2), list_price NUMBER(14,2),
 supplier_id VARCHAR2(20) NOT NULL
);
CREATE TABLE retailx_stg_product_updates (
 raw_id NUMBER PRIMARY KEY, batch_id VARCHAR2(100) NOT NULL,
 file_id VARCHAR2(64) NOT NULL, row_no NUMBER NOT NULL,
 product_id VARCHAR2(20) NOT NULL, product_name VARCHAR2(200),
 category VARCHAR2(100), unit_cost NUMBER(14,2), list_price NUMBER(14,2),
 supplier_id VARCHAR2(20) NOT NULL, effective_from DATE NOT NULL
);
CREATE TABLE retailx_stg_sales (
 raw_id NUMBER PRIMARY KEY, batch_id VARCHAR2(100) NOT NULL,
 file_id VARCHAR2(64) NOT NULL, row_no NUMBER NOT NULL,
 transaction_id VARCHAR2(50) NOT NULL, transaction_ts TIMESTAMP NOT NULL,
 store_id VARCHAR2(20) NOT NULL, customer_id VARCHAR2(20),
 product_id VARCHAR2(20) NOT NULL, quantity NUMBER NOT NULL,
 unit_price NUMBER(14,2) NOT NULL, discount_pct NUMBER(7,4) NOT NULL,
 payment_method VARCHAR2(30) NOT NULL, channel VARCHAR2(30) NOT NULL,
 gross_amount NUMBER(16,2) NOT NULL, net_amount NUMBER(16,2) NOT NULL
);
CREATE TABLE retailx_stg_inventory (
 raw_id NUMBER PRIMARY KEY, batch_id VARCHAR2(100) NOT NULL,
 file_id VARCHAR2(64) NOT NULL, row_no NUMBER NOT NULL,
 movement_id VARCHAR2(50) NOT NULL, movement_ts TIMESTAMP NOT NULL,
 store_id VARCHAR2(20) NOT NULL, product_id VARCHAR2(20) NOT NULL,
 movement_type VARCHAR2(30) NOT NULL, quantity_delta NUMBER NOT NULL,
 reference_id VARCHAR2(50)
);
CREATE TABLE retailx_stg_activity (
 raw_id NUMBER PRIMARY KEY, batch_id VARCHAR2(100) NOT NULL,
 file_id VARCHAR2(64) NOT NULL, row_no NUMBER NOT NULL,
 event_id VARCHAR2(50) NOT NULL, event_ts TIMESTAMP NOT NULL,
 customer_id VARCHAR2(20), event_type VARCHAR2(30) NOT NULL,
 device_type VARCHAR2(50), device_os VARCHAR2(50),
 campaign VARCHAR2(100), context_source VARCHAR2(100)
);

-- One outcome per raw record. V is internal and must not survive a successful run.
CREATE TABLE retailx_outcome (
 raw_id NUMBER PRIMARY KEY REFERENCES retailx_raw(raw_id),
 batch_id VARCHAR2(100) NOT NULL, entity VARCHAR2(30) NOT NULL,
 file_id VARCHAR2(64) NOT NULL, row_no NUMBER NOT NULL,
 business_key VARCHAR2(200), status CHAR(1) NOT NULL,
 reason_code VARCHAR2(100), reason_details VARCHAR2(1000),
 CONSTRAINT rx_out_status_ck CHECK (status IN ('V','A','R','Q'))
);
CREATE INDEX rx_out_batch_ix ON retailx_outcome(batch_id, entity, business_key);
CREATE TABLE retailx_rejects (
 raw_id NUMBER PRIMARY KEY REFERENCES retailx_raw(raw_id),
 batch_id VARCHAR2(100) NOT NULL, reason_code VARCHAR2(100) NOT NULL,
 reason_details VARCHAR2(1000), original_payload CLOB NOT NULL,
 rejected_at TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL
);
CREATE TABLE retailx_duplicate_quarantine (
 raw_id NUMBER PRIMARY KEY REFERENCES retailx_raw(raw_id),
 batch_id VARCHAR2(100) NOT NULL, reason_code VARCHAR2(100) NOT NULL,
 reason_details VARCHAR2(1000), original_payload CLOB NOT NULL,
 quarantined_at TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL
);
CREATE INDEX rx_supplier_ref_ix ON retailx_stg_suppliers(batch_id,supplier_id);
CREATE INDEX rx_store_ref_ix ON retailx_stg_stores(batch_id,store_id);
CREATE INDEX rx_customer_ref_ix ON retailx_stg_customers(batch_id,customer_id);
CREATE INDEX rx_product_ref_ix ON retailx_stg_products(batch_id,product_id);
