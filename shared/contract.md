# Shared interface v1

M1 maintains this file. Agree on changes with the receiving member before merging. The names below are implementation targets. The local implementation uses a single typed rx_stage table and rx_accepted view. Filter by dataset instead of separate STG tables. The SQL below describes logical interfaces.

| From and to | Interface | Required information |
|---|---|---|
| M1 to M2 and M3 | Private run manifest, one entry per file | batch_id, dataset, file_id, filename, raw_uri, source_count, schema_version |
| M3 to M2 | Flattened event rows produced by the Spark module | batch_id, file_id, row_no, event_id, event_ts, customer_id, event_type, device_type, device_os, campaign, context_source, raw_line, parse_error |
| M2 to M4 and M3 | Oracle STG_SALES, STG_MOVEMENTS and STG_ACTIVITY | Accepted rows with dictionary fields, typed dates and amounts, batch_id, file_id and row_no. Keep raw payloads in restricted tables. Provide the same pattern for STG_CUSTOMERS, STG_PRODUCTS, STG_PRODUCT_UPDATES, STG_SUPPLIERS and STG_STORES. |
| M4 to M3 | DIM_DATE and DIM_CUSTOMER | date_key for local calendar date and customer_key for customer_id. Use key 0 for unknown customers. |
| M2 and M4 to M1 | Oracle batch audit | Per file, source_count = accepted_count + rejected_count + quarantined_count. Per sales batch, compare fact count and decimal net sum to accepted staging before commit. |
| M1 to M5 | Private S3 release manifest | batch_id, dataset, partition_uri, expected_count, expected_net for sales, schema_version. Include only committed rows. Share the manifest URI, not raw payloads, in the restricted run log. |
| M5 to M1 | Workflow result | batch_id, status, execution ID, observed count and net, error code if any. Only verified IDs enter the reporting view. |

## Conventions

- Use sample_v1 in a disposable test schema and oct26_v1 for the original full batch. The integrated runner alone starts these loads. Retry the same identity on failure. Never mix a partial pilot with the full baseline.
- Identify files by dataset and SHA-256 of unchanged bytes. Use 1-based record numbers after the CSV header and 1-based line numbers for JSONL. shared/source_files.json is an original-package fingerprint, not the daily manifest or incident validator.
- Use India local time, a midnight product boundary on 16 October and decimal amounts. Validate row contents before comparing duplicates. Keep one identical valid copy in stable file and row order. Quarantine every competing valid row for a conflicting ID within the batch. Never overwrite an already committed fact.
- M2 and M4 implement database procedures without internal commits. M1 invokes validation and the warehouse transaction in sequence. The local runner rolls back the whole batch on failure. Preserve the originals and capture the structured failure log. M3 supplies the activity SQL as a separate file. M4 defines its place in the load order.
- Log counts, identifiers and error codes only. Share synthetic samples through Git. Use private storage and individual authorized access for restricted data.
