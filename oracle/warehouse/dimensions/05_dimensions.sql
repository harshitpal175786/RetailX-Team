CREATE TABLE dim_date (date_key DATE PRIMARY KEY, month_key VARCHAR2(7), quarter_key VARCHAR2(7));
CREATE TABLE dim_customer (customer_key VARCHAR2(128) PRIMARY KEY, customer_name VARCHAR2(300), city VARCHAR2(100));
INSERT INTO dim_customer VALUES ('0','Unknown','Unknown');
CREATE TABLE dim_store (store_id VARCHAR2(128) PRIMARY KEY, store_name VARCHAR2(300), city VARCHAR2(100), opened DATE);
CREATE TABLE dim_supplier (supplier_id VARCHAR2(128) PRIMARY KEY, supplier_name VARCHAR2(300), city VARCHAR2(100));
CREATE TABLE dim_channel (channel VARCHAR2(40) PRIMARY KEY);
CREATE TABLE dim_payment (payment VARCHAR2(40) PRIMARY KEY);
INSERT INTO dim_channel VALUES ('Store');
INSERT INTO dim_channel VALUES ('Web');
INSERT INTO dim_channel VALUES ('Mobile');
INSERT INTO dim_payment VALUES ('UPI');
INSERT INTO dim_payment VALUES ('Card');
INSERT INTO dim_payment VALUES ('Cash');
INSERT INTO dim_payment VALUES ('NetBanking');
CREATE TABLE dim_product (
 product_key VARCHAR2(150) PRIMARY KEY, product_id VARCHAR2(128) NOT NULL,
 product_name VARCHAR2(300), category VARCHAR2(100) NOT NULL, list_price NUMBER(18,2) NOT NULL,
 supplier_id VARCHAR2(128) NOT NULL REFERENCES dim_supplier, valid_from DATE NOT NULL, valid_to DATE NOT NULL,
 UNIQUE(product_id,valid_from), CHECK(valid_from<valid_to)
);
CREATE TABLE fact_sales (
 transaction_id VARCHAR2(128) PRIMARY KEY, batch_id VARCHAR2(64), file_id VARCHAR2(64), row_no INTEGER,
 sold_at DATE, date_key DATE NOT NULL REFERENCES dim_date, customer_key VARCHAR2(128) NOT NULL REFERENCES dim_customer,
 store_id VARCHAR2(128) NOT NULL REFERENCES dim_store, product_key VARCHAR2(150) NOT NULL REFERENCES dim_product,
 qty NUMBER, unit_price NUMBER(18,2), discount_rate NUMBER, gross_amount NUMBER(18,2), net_amount NUMBER(18,2) NOT NULL,
 channel VARCHAR2(40) NOT NULL REFERENCES dim_channel, payment VARCHAR2(40) NOT NULL REFERENCES dim_payment
);
CREATE TABLE fact_inventory (
 movement_id VARCHAR2(128) PRIMARY KEY, batch_id VARCHAR2(64),file_id VARCHAR2(64),row_no INTEGER,
 date_key DATE NOT NULL REFERENCES dim_date,store_id VARCHAR2(128) NOT NULL REFERENCES dim_store,
 product_key VARCHAR2(150) NOT NULL REFERENCES dim_product,movement_type VARCHAR2(64),quantity_delta NUMBER
);
CREATE TABLE fact_activity (
 event_id VARCHAR2(128) PRIMARY KEY, batch_id VARCHAR2(64),file_id VARCHAR2(64),row_no INTEGER,
 event_ts DATE, date_key DATE NOT NULL REFERENCES dim_date, customer_key VARCHAR2(128) NOT NULL REFERENCES dim_customer,
 event_type VARCHAR2(64),device_type VARCHAR2(64),device_os VARCHAR2(64),campaign VARCHAR2(128),context_source VARCHAR2(128)
);
CREATE INDEX rx_sales_daily ON fact_sales(store_id,date_key);
