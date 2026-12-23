# RetailX | First team run

**Goal for the first integration meeting** — Load the nine files in `tests/sample/` twice. The second run must add zero facts. Both runs should show two sales totaling 280.00, one activity event and a net stock change of +7.

The starter includes a file checker, fixture tests and a connection check. **The filenames under step 3 are proposed deliverables to create.** The end-to-end loader, Oracle scripts and cloud workflow are still to be built.

## 1. Open the same project on five computers

The repository owner confirms all four teammates have access to the private repository. On the original Mac, use the existing checkout.

```sh
cd ~/Downloads/STUDENT_PACKAGE/RetailX-Team
git status -sb
git pull --ff-only origin main
code .
```

Each teammate with no local checkout can run these commands from their preferred parent directory.

```sh
git clone https://github.com/harshitpal175786/RetailX-Team.git
cd RetailX-Team
code .
```

If the code command is unavailable, use **File > Open Folder** in VS Code. Select the folder containing README.md, python, oracle and aws. In the VS Code terminal, run the following from that folder. Windows users can substitute `py -3` for `python3`.

```sh
git rev-parse --short HEAD
python3 shared/check_inputs.py oracle/raw/source
python3 -m unittest discover -s tests -v
```

Compare the commit ID across computers. Expect 38 matching files and four passing starter tests. Read [the shared contract](../shared/contract.md) and [pilot assertions](../tests/README.md). Agree on a name for each role below and use the same assignments through the demo.

## 2. Divide the first 20 minutes

| Owner | First branch | First action | Send to the team |
|---|---|---|---|
| M1 · integration lead | `m1/runner` | Open [VS Code setup](vscode.md), create the Python environment and reserve one computer to run the integrated load. | Commit ID, batch ID sample_v1 and the pilot file list |
| M2 · Oracle | `m2/validation` | Connect to an isolated test schema and run `SELECT 1 FROM dual;`. Draft raw and staging table columns. | Connection method to M1 and column definitions to M3 and M4 |
| M3 · events | `m3/events` | Open `tests/sample/customer_activity.jsonl`. Test Spark locally or in an isolated Glue job. | Event field names and one synthetic output row to M2 |
| M4 · warehouse | `m4/warehouse` | Read both sample product files and sales dates. Agree on the date and customer keys. | Key definitions to M3 and expected sales totals to M1 and M5 |
| M5 · AWS | `m5/cloud` | Set up a private pilot prefix and upload the sample sales file for 15 October. Grant M1 access under their own identity. | Region, bucket and exact object key to M1 |

Each member runs `git switch -c BRANCH` once, replacing BRANCH with their own entry. Keep passwords and keys out of messages and Git. M1 runs **Terminal > Run Task > RetailX - Check S3 and Oracle** after M2 and M5 provide the connection details. This checks read access only. While access is being set up, the others continue with synthetic records.

## 3. Create the first deliverables in parallel

### M1 · Python and reconciliation

1. Create `python/profiling/profile.py`. Scan CSV and JSONL files, count data rows, list fields and calculate null rates. Profile the pilot first, then report at least eight quality issues in the full dataset.
2. Create `python/ingestion/load_raw.py`. Accept a manifest containing file IDs and local or S3 locations. Bind the original fields and record numbers into M2's raw tables. Route JSONL through M3 once.
3. Create `python/runner/run.py` with batch and input arguments. Record per-file totals in `reconciliation/` code and write actual run logs outside Git. M1 alone starts the shared load.
4. Hand M2 and M3 a manifest of nine files and twelve data records. Coordinate five validation tests with M2.

### M2 · Oracle ingestion and validation

1. Write `oracle/raw/01_tables.sql` and `oracle/staging/02_tables.sql`. Include batch, file and row identifiers. Never edit `oracle/raw/source/`.
2. Add `oracle/rejects/03_outcomes.sql` and `oracle/plsql/04_validate.sql`. Validate references, dates, quantities, prices and discounts before comparing duplicate keys. Keep every rejected or quarantined record with its reason.
3. Test zero quantity, impossible date, missing product, discount of 1 and blank customer. Expose accepted staging rows to M4 and M3. Send M1 per-file outcome counts.

### M3 · PySpark and event facts

1. Create `aws/glue/pyspark/flatten_events.py`. Preserve original line numbers and malformed lines. Extract device type, OS, campaign and source. Test with the single synthetic event while M2 builds tables.
2. Give M2 the structured event row using the agreed contract. It must contain Android and test-app. Use [the S3 exchange](../exchange/) unless Glue-to-Oracle JDBC was separately verified.
3. Write `oracle/warehouse/activity/08_activity.sql` against accepted events and M4's dimension keys. Assert one fact per event ID after replay.

### M4 · Warehouse and SQL reports

1. Write `oracle/warehouse/dimensions/05_dimensions.sql` and `oracle/warehouse/scd2/06_products.sql`. Include customer key 0. Close the old product version at midnight on 16 October.
2. Write `oracle/warehouse/facts/07_facts.sql`. Load sales and signed inventory movements. Use transaction selling price. Verify Sports nets 180.00 and Electronics nets 100.00 even though the new list price is 120.00.
3. Add the ten required reports in `oracle/analytics/`. Share accepted sales count and net with M5. Save before and after plans for one tuned query.

### M5 · S3, Athena and automation

1. Document the private raw, exchange and candidate prefixes in `aws/s3/`. Keep pilot data separate from the real batch. Coordinate access, a budget alert and cleanup.
2. Create table definitions in `aws/glue/catalog/` and `aws/athena/check_batch.sql`. Use a synthetic Parquet export while waiting for M1. Check count and net revenue by batch ID.
3. Build the manifest trigger in `aws/lambda/`, orchestration in `aws/step_functions/` and failure logging in `aws/cloudwatch/`. Approve results only after Athena matches Oracle. Demonstrate a deliberate mismatch and retry.

## 4. Share code and assemble the pilot

Commit only your files. Example for M3's first change:

```sh
git add aws/glue/pyspark/flatten_events.py
git diff --cached
git commit -m "Flatten the sample activity event"
git push -u origin HEAD
```

Open a pull request to main. Include the phase, changed files, test result, receiving member and any blocker. M2 reviews event fields, M4 reviews staging, M3 reviews dimension keys, and M5 reviews the export format. M1 coordinates merges. M2 reviews M1's loader.

On a clean checkout of the merged main branch, M1 runs the implementation in this order.

1. Deploy schema objects and validation procedures. M2 confirms the test schema is ready before any inserts.
2. Register all nine files under sample_v1. Load master data, the product update, sales, movements and M3's event output. Run validation.
3. M2 demonstrates four sales inputs split into two accepted, one rejected and one duplicate. M4 builds dimensions before sales and inventory facts. M3 loads activity.
4. M1 checks counts, keys and exact sales totals before committing the warehouse transaction. Roll back changes on a mismatch and preserve the audit record.
5. Export committed rows to the pilot S3 prefix. M5 checks Athena. Replay sample_v1. Stop if any extra facts appear or totals change.

## 5. Move to the October batch

Use a clean integration schema and a separate S3 prefix. Record the merged commit and batch ID oct26_v1. M1 uploads the original files unchanged and starts the full run. M2 accounts for 300,500 sales inputs. M3 accounts for 20,000 event lines. M4 verifies 50,000 movement inputs and 180 product updates. M5 compares the Oracle and Athena results.

For the incident exercise, replay a renamed copy and add a column to a disposable test copy. Check that the previous approved totals remain available. Each member saves sanitized evidence in [docs/evidence](evidence/). Follow [the timed phase plan](phases.md) for the final demo and submission.
