-- Run once. Populate only from an authoritative opening balance source.
-- opening_qty is stock immediately before movements on opening_date.
CREATE TABLE inventory_opening (
  batch_id VARCHAR2(100) NOT NULL,
  store_id VARCHAR2(20) NOT NULL,
  product_id VARCHAR2(20) NOT NULL,
  opening_date DATE NOT NULL,
  opening_qty NUMBER NOT NULL,
  CONSTRAINT rx_inv_open_pk PRIMARY KEY (batch_id,store_id,product_id),
  CONSTRAINT rx_inv_open_day_ck CHECK (opening_date=TRUNC(opening_date))
);
