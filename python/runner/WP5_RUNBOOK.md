# WP5 engineering

Run commands from the repository root. The runner emits JSON lines with
timestamps, event names, batch IDs and counts. It never logs raw records.

## Manifest and validation runner

```powershell
python -m python.runner.run_pipeline --root tests/sample --batch sample_v1 --manifest work/sample_manifest.json
python -m python.runner.run_pipeline --root tests/sample --batch sample_v1 --manifest work/sample_manifest.json --execute
```

Without `--execute` the runner only computes or checks the manifest.
Execution requires the WP2 schema and the usual ORACLE_DSN and ORACLE_USER
environment variables. The password is prompted when ORACLE_PASSWORD is unset.
Use a disposable schema for sample_v1. Raw landing commits before validation.
Validation failures roll back derived changes. The same batch and file hashes
reuse raw records. A changed manifest is rejected.

For the original full batch, use `--root data/raw --batch oct26_v1`.
For S3, use `--bucket BUCKET --prefix raw/` instead of `--root`.
Add `--warehouse` to execute the WP3 load and reconciliation in the
validation transaction. Run the integrated pipeline serially. Store manifests
under the ignored private work directory.

## Pandas diagnostics

```powershell
python -m python.runner.profile_sample tests/sample/sales_2026-10-15.csv --rows 1000
```

The sample profile and Python rule previews are diagnostic. Oracle's
RETAILX_QUALITY package makes the final quality decisions.

## PySpark flattening

With Java and PySpark installed, run from a Spark environment.

```powershell
spark-submit aws/glue/pyspark/flatten_activity.py --input tests/sample/customer_activity.jsonl --output work/activity_sample_v1 --batch sample_v1
```

The Parquet output contains batch ID, SHA-256 file ID, 1-based row number,
flattened device/context fields, raw line and parse error. It follows the
M3 to M2 handoff columns. The output path must be new. For large individual
JSONL files, split upstream into bounded files because binaryFile reads each
file into a Spark row. The Oracle runner currently lands original JSONL and
performs its own equivalent flattening; it does not consume the Parquet output.

## Tests

```powershell
python -m unittest discover -s tests -v
```

The tests cover required keys, date parsing, quantities, numeric values,
discount bounds, payment/channel domains, amount consistency and identity.
Oracle integration and Spark execution require their respective environments.
