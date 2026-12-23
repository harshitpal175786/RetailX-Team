# Glue sales transformation

Create a Glue 5.0 Spark job using [curate_sales.py](curate_sales.py). Supply
these job parameters with your actual S3 paths. The source must contain only
sales CSV files. Each master path must point to its own CSV file or prefix.

```text
--BATCH_ID oct26_v1
--SOURCE_PATH s3://YOUR_BUCKET/raw/sales/
--STORE_PATH s3://YOUR_BUCKET/raw/stores/stores.csv
--PRODUCT_PATH s3://YOUR_BUCKET/raw/products/products.csv
--CUSTOMER_PATH s3://YOUR_BUCKET/raw/customers/customers.csv
--OUTPUT_PATH s3://YOUR_BUCKET/processed/sales/batch_id=oct26_v1/attempt=001/
```

Glue supplies `JOB_NAME`. If your bucket uses
`raw/entity=sales/file_id=.../`, point SOURCE_PATH at
`raw/entity=sales/` and use the matching master paths. Confirm the actual
object names in S3 before running.

The job expects the 12 sales columns in the order shown in the script and
one CSV record per physical line. It checks the header, parses and validates
rows, checks master IDs, and separates accepted, rejected and quarantined
records. Blank customer IDs are allowed. Identical valid duplicates retain
one copy. All valid rows with conflicting values for the same transaction ID
are quarantined. Invalid rows are rejected before duplicate classification.
The reconciliation JSON records the three counts and their difference.

The output contains `accepted/`, `rejected/`, `quarantine/` and
`reconciliation/`. Use a fresh attempt prefix on retry. A failed write can
leave partial output, so use the reconciliation report and successful Glue
job status before consuming an attempt. Header changes fail the job.

For evidence, capture the successful Glue run, its CloudWatch reconciliation
log, and the output prefixes. This script has not been run in your AWS account.
