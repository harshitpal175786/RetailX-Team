# WP7 data-quality checkpoint

The checkpoint compares incoming file identities and schemas with a recorded
closed batch. It holds changed, duplicate and malformed inputs before Oracle
execution. It never updates committed facts or deletes source files.

## Demonstrate with synthetic files

Run from the repository root in PowerShell. Choose a fresh work directory if
these paths already exist.

```powershell
python -m python.runner.make_wp7_fixtures --output work/wp7_demo
python -m python.runner.batch_checkpoint snapshot --root tests/sample --batch sample_v1 --output work/wp7_demo/baseline.json
python -m python.runner.batch_checkpoint check --root work/wp7_demo/schema --batch sample_v1 --baseline work/wp7_demo/baseline.json --output work/wp7_demo/schema_report.json --quarantine-dir work/wp7_demo/held
python -m python.runner.batch_checkpoint check --root work/wp7_demo/duplicate --batch sample_v1 --baseline work/wp7_demo/baseline.json --output work/wp7_demo/duplicate_report.json --quarantine-dir work/wp7_demo/held
```

Both checks intentionally exit with code 2 and status HOLD. The schema case
holds 3 records. The duplicate case holds all 12 incoming copies. The original
sample files remain unchanged. JSON reports include per-file reason codes.

## Protect an existing batch

Use the exact original source files for the snapshot only after confirming
their batch identity and committed totals in Oracle. A snapshot alone does
not prove that a database batch was committed.

```powershell
python -m python.runner.batch_checkpoint snapshot --root data/raw --batch oct26_v1 --output work/oct26_v1_baseline.json
```

The runner can enforce the gate before opening an Oracle connection.
Use a new report filename for each attempt.

```powershell
python -m python.runner.run_pipeline --root data/raw --batch oct26_v1 --execute --warehouse --checkpoint-baseline work/oct26_v1_baseline.json --checkpoint-report work/replay_report.json
```

An exact replay of this closed batch is held without database writes.
An unseen batch with new files can proceed to Oracle validation. The gate
does not replace Oracle business-key checks or warehouse reconciliation.
Changed files with a known name require review. Keep a corrected source
version and a new batch identity after approval.

## Reconciliation evidence

Run [07_reliability.sql](../../oracle/validation/07_reliability.sql) before and
after the checkpoint in the same Oracle schema. Compare file counts, outcomes,
fact count and net revenue. Save the two results and the checkpoint reports.

For held files, the checkpoint report balances incoming source records against
quarantined records plus records pending Oracle validation. Pending records
are not accepted. Unreadable files have an unknown count and require review.
After a new batch is validated, use the Oracle report for the final
accepted/rejected/quarantined balance.

## Recovery

Review the reason code and held copy. Keep the committed batch unchanged.
For an identical replay, use the existing committed result. For a corrected
new input, assign a new batch ID, review its schema, and run the normal
validation and warehouse reconciliation after the gate passes.
