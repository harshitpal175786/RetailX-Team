INSERT INTO rx_outcome
WITH checked AS (
 SELECT s.*,
 CASE
 WHEN parse_error IS NOT NULL THEN parse_error
 WHEN COALESCE(LENGTH(TRIM(business_id)),0)=0 THEN 'MISSING_KEY'
 WHEN dataset <> 'suppliers' AND dataset <> 'products' AND occurred_at IS NULL THEN 'BAD_DATE'
 WHEN dataset IN ('products','product_updates') AND
   (price IS NULL OR price<0 OR category IS NULL OR NOT EXISTS
    (SELECT 1 FROM rx_outcome d WHERE d.dataset='suppliers' AND d.business_id=s.supplier_id AND d.outcome='ACCEPTED'))
 THEN 'BAD_PRODUCT'
 WHEN dataset IN ('product_updates','sales','inventory_movements') AND NOT EXISTS
   (SELECT 1 FROM rx_outcome d WHERE d.dataset='products' AND d.business_id=s.product_id AND d.outcome='ACCEPTED')
 THEN 'UNKNOWN_PRODUCT'
 WHEN dataset IN ('sales','inventory_movements') AND NOT EXISTS
   (SELECT 1 FROM rx_outcome d WHERE d.dataset='stores' AND d.business_id=s.store_id AND d.outcome='ACCEPTED')
 THEN 'UNKNOWN_STORE'
 WHEN dataset IN ('sales','customer_activity') AND customer_id IS NOT NULL AND NOT EXISTS
   (SELECT 1 FROM rx_outcome d WHERE d.dataset='customers' AND d.business_id=s.customer_id AND d.outcome='ACCEPTED')
 THEN 'UNKNOWN_CUSTOMER'
 WHEN dataset IN ('sales','inventory_movements') AND
   (qty IS NULL OR qty<>ROUND(qty) OR (dataset='sales' AND qty<=0)) THEN 'BAD_QUANTITY'
 WHEN dataset='inventory_movements' AND (event_type IS NULL OR event_type NOT IN ('SALE','RETURN','ADJUSTMENT','RECEIPT')) THEN 'BAD_MOVEMENT'
 WHEN dataset='customer_activity' AND (event_type IS NULL OR event_type NOT IN ('view','search','add_to_cart','checkout')) THEN 'BAD_EVENT'
 WHEN dataset='sales' AND (price IS NULL OR price<0 OR price<>ROUND(price,2)) THEN 'BAD_PRICE'
 WHEN dataset='sales' AND (discount_rate IS NULL OR discount_rate NOT BETWEEN 0 AND 1) THEN 'BAD_DISCOUNT'
 WHEN dataset='sales' AND (gross IS NULL OR ROUND(price*qty,2)<>gross) THEN 'BAD_GROSS'
 WHEN dataset='sales' AND (net IS NULL OR net<>ROUND(net,2) OR ROUND(ABS(net-gross*(1-discount_rate)),9)>0.005) THEN 'BAD_NET'
 WHEN dataset='sales' AND (payment IS NULL OR payment NOT IN ('UPI','Card','Cash','NetBanking')) THEN 'BAD_PAYMENT'
 WHEN dataset='sales' AND (channel IS NULL OR channel NOT IN ('Store','Web','Mobile')) THEN 'BAD_CHANNEL'
 END AS issue
 FROM rx_stage s WHERE batch_id=:batch AND dataset=:kind
), ranked AS (
 SELECT c.*,
 ROW_NUMBER() OVER (PARTITION BY business_id,issue ORDER BY file_id,row_no) AS seq,
 MIN(fingerprint) OVER (PARTITION BY business_id,issue) AS lo,
 MAX(fingerprint) OVER (PARTITION BY business_id,issue) AS hi
 FROM checked c
), decisions AS (
 SELECT r.*, CASE
 WHEN issue IS NOT NULL THEN issue
 WHEN EXISTS (SELECT 1 FROM rx_outcome o WHERE o.dataset=r.dataset AND o.business_id=r.business_id AND o.outcome='ACCEPTED')
 THEN 'PREVIOUSLY_LOADED'
 WHEN lo<>hi THEN 'KEY_CONFLICT'
 WHEN seq>1 THEN 'DUPLICATE' END AS decision
 FROM ranked r
)
SELECT batch_id,dataset,file_id,row_no,business_id,
 CASE WHEN decision IS NULL THEN 'ACCEPTED'
 WHEN issue IS NULL OR issue='SCHEMA_DRIFT' THEN 'QUARANTINED' ELSE 'REJECTED' END,decision
FROM decisions
