# WP2 Oracle ingestion

## Setup

Use an Oracle 19c or later development schema and SQL Developer. The installation
creates tables, indexes, triggers and a package. Oracle DDL commits implicitly.
Run [install_wp2.sql](install_wp2.sql) once using **Run Script (F5)**. Check
USER_ERRORS if compilation fails. Do not rerun installation over existing tables.

Install the Python dependencies from the project root.

```powershell
python -m pip install -r python/ingestion/requirements.txt
$env:ORACLE_DSN = "localhost:1521/XEPDB1"
$env:ORACLE_USER = "<development_schema>"
```

Use your actual service name and schema. The loader prompts for the password
when ORACLE_PASSWORD is unset. For S3, boto3 uses the configured AWS credential
provider. No S3 writes are performed.

## Sample first

```powershell
python python/ingestion/load_raw.py --root tests/sample --batch sample_v1 --validate
```

Open [04_reconciliation.sql](validation/04_reconciliation.sql) and run with F5.
Set `batch_id` to the batch you want to inspect. The sample target is four sales
records, two accepted, one rejected for zero quantity and one duplicate copy
quarantined. Accepted sales net is 280.00. A blank customer remains NULL in
staging for the warehouse's unknown-customer key 0 mapping.

## Full source

```powershell
python python/ingestion/load_raw.py --bucket retailx-datawarehouse-2026 --prefix raw/ --batch oct26_v1 --validate
```

Use the actual bucket name. For the local original package, replace
`--bucket ... --prefix raw/` with `--root data/raw`. The loader discovers
CSV and JSONL files recursively. It recognizes the original filenames and
checks CSV headers against schema v1. Use a new batch ID for a changed
manifest. A retry with the same batch and identical file hashes reuses raw rows.

## Processing and reconciliation

The loader stores each source file's SHA-256, URI, count and schema status.
It preserves each CSV record's original text and each JSONL line in a CLOB,
alongside parsed fields and a canonical row hash. Record numbers start at 1
after the CSV header or at line 1 for JSONL. Input must be UTF-8. A malformed
CSV quoting structure or undecodable file stops landing the batch, since its
record boundaries cannot be reliably established.

Raw landing commits before validation. The package processes masters before
dependent records, converts dates and numbers, checks domains, references and
amounts, and writes accepted rows to entity-specific typed staging tables.
Missing customer IDs are allowed for sales and activity. A nonblank unknown
customer is rejected. Each rejected row records its first failed rule and
original payload. Header or unexpected JSON-field drift holds every row in
that file as a reject.

After validation, identical valid copies keep the first filename/record in
stable order. Additional copies go to duplicate quarantine. If valid rows
share a business key but have different canonical payloads, all competing
rows go to quarantine. Invalid rows never participate in duplicate selection.
Thus every raw record has exactly one final outcome.

For each file, the report checks
`source_count = accepted_count + rejected_count + duplicate_quarantined_count`
and verifies the landed count. A nonzero difference or FAIL requires review.
The procedure does not commit; the loader commits successful validation and
rolls back derived changes on failure. Raw records remain available for retry.
The raw and source-file triggers block ordinary UPDATE and DELETE operations.
Database administrative operations are outside this DML control.

The package can also be called manually after a complete landing:

```sql
BEGIN
  retailx_quality.validate_batch('sample_v1');
END;
/
COMMIT;
```

Validation rebuilds only this batch's derived staging and outcomes. Coordinate
with the warehouse owner before revalidating a batch already consumed by a
warehouse process. This implementation does not load warehouse facts or
publish processed S3 objects.
