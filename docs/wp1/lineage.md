# WP1 · Business keys, grain and lineage

[Investigation report](README.md) · [File inventory](inventory.csv) · [Column profiles](columns.csv)

## What one record represents

| Source | Business key | Grain | Destination |
|---|---|---|---|
| sales_*.csv | transaction_id | One supplied transaction for one product. A repeated ID is investigated before counting bills. | fact_sales |
| customers.csv | customer_id | One customer | dim_customer |
| stores.csv | store_id | One physical store | dim_store |
| suppliers.csv | supplier_id | One supplier | dim_supplier |
| products.csv | product_id | One baseline product | dim_product |
| products_update_20261016.csv | product_id and effective_from | One effective version of one product | dim_product |
| inventory_movements.csv | movement_id | One signed stock movement for one product and store | fact_inventory |
| customer_activity.jsonl | event_id | One customer action per JSON line, with embedded device and context | fact_activity |

**Sales assumption.** There is no bill-line identifier. The dictionary defines transaction_id as the business key, so each accepted ID counts as a bill. Neither reference_id nor customer_id uniquely identifies a stock movement or event.

## Trace a row

1. [Profiling](../../python/profiling/profile_inputs.py) records the source filename, byte size, SHA-256 file ID and row count. The loader records the dataset, batch ID and ingestion time in rx_files.
2. [Ingestion](../../python/ingestion/load_raw.py) stores the original record in rx_raw.payload. The physical key is (dataset, file_id, row_no). Row numbers start at one after a CSV header or at the first JSON line. The first business key in each source also populates business_id.
3. [Conversion](../../oracle/staging/convert.sql) builds rx_stage. [Classification](../../oracle/validation/classify.sql) stores one outcome per physical key in rx_outcome. rx_rejects joins rejected and quarantined rows back to their payloads. rx_accepted supplies the warehouse.
4. Facts carry batch_id, file_id and row_no. Use the source dataset from the table above to retrieve the source payload. Dimensions retain business keys. Trace dimension values through their accepted business keys and effective dates.
5. [Reporting](../../oracle/analytics/analytical_queries.sql) uses store city for sales and customer city for spend. [The sales export](../../python/runner/export.py) contains only transaction_id and net_amount. Reporting excludes unknown customers from buyer-level metrics.

## Field mapping

Column names below refer to the current [warehouse definitions](../../oracle/warehouse/dimensions/05_dimensions.sql). A payload-only field is preserved in rx_raw but unavailable as a typed reporting column.

### Sales

| Source | Raw → stage | Target or calculation |
|---|---|---|
| transaction_id | business_id | fact_sales.transaction_id |
| transaction_ts | ts_text → occurred_at | sold_at and local date_key |
| store_id | store_id | store_id → dim_store |
| customer_id | customer_id | customer_key → dim_customer, with 0 for blank IDs |
| product_id | product_id | product_key found by product and sale timestamp |
| quantity | qty_text → qty | qty, a positive whole number |
| unit_price | price_text → price | unit_price, the actual selling price |
| discount_pct | discount_text → discount_rate | discount_rate, a fraction between 0 and 1 |
| gross_amount | gross_text → gross | gross_amount checked against quantity × unit_price |
| net_amount | net_text → net | net_amount checked against gross × (1 − discount_rate) |
| payment_method | payment | payment → dim_payment |
| channel | channel | channel → dim_channel |

### Master records

| Source | Input fields | Staging and target |
|---|---|---|
| customers | customer_id, customer_name, city | customer_id, label, city → dim_customer.customer_key, customer_name, city |
| customers | signup_date | ts_text → occurred_at for validation only |
| customers | segment, email | Payload only |
| stores | store_id, store_name, city, open_date | store_id, label, city, occurred_at → dim_store.store_id, store_name, city, opened |
| stores | region | Payload only |
| suppliers | supplier_id, supplier_name, supplier_city | supplier_id, label, city → dim_supplier.supplier_id, supplier_name, city |
| suppliers | risk_tier | Payload only |
| products and updates | product_id, product_name, category, list_price, supplier_id | product_id, label, category, price, supplier_id → dim_product.product_id, product_name, category, list_price, supplier_id |
| products and updates | unit_cost | Payload only. Margin reporting would require an additional typed field. |
| updates | effective_from | ts_text → occurred_at → previous valid_to and new valid_from |

The [product history script](../../oracle/warehouse/scd2/06_products.sql) creates baseline keys ending in @base and update keys ending in the effective date. A version applies from its start, inclusive, until its end, exclusive. The supplied update has one date. The current classifier compares update IDs within that dataset by product_id alone. Multiple future update dates would require version-aware duplicate handling.

**Trace example.** P00387 was Electronics on 15 October. Its category became Personal Care on 16 October and the list price changed from 4,147.86 to 4,182.06. Transaction T00001092 on 16 October maps to Personal Care but uses the transaction price of 4,147.86. With a 10% discount it contributes 3,733.07 to revenue.

### Inventory and activity

| Source | Input fields | Staging and target |
|---|---|---|
| inventory | movement_id, movement_ts | business_id, occurred_at → fact_inventory.movement_id, date_key. Only a date was supplied. |
| inventory | store_id, product_id | store_id and product lookup at movement time → store_id, product_key |
| inventory | movement_type, quantity_delta | event_type, qty → movement_type, quantity_delta. Sum signed changes once. |
| inventory | reference_id | Payload only |
| activity | event_id, event_ts | business_id, occurred_at → fact_activity.event_id, event_ts, date_key |
| activity | customer_id, event_type | customer_id, event_type → customer_key, event_type |
| activity | device.type, device.os | device_type, device_os → columns of the same names |
| activity | context.campaign, context.source | campaign, context_source → columns of the same names |

[Event flattening](../../aws/glue/pyspark/flatten_events.py) preserves line identity and parse failures. Date, payment and channel dimensions are generated from the October calendar and dictionary domains. The absence of a valid 31 October file is a coverage gap. No opening inventory balance is supplied, so net changes alone cannot establish actual stock on hand.
