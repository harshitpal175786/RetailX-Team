# Phase 3 | Local execution

Run commands from the repository root with Python 3.11–3.13. No S3 bucket, AWS credentials or cloud deployment are needed. The default mode is an offline rehearsal using SQLite and PyArrow. Oracle and Spark are required for challenge acceptance and have separate switches below.

## 1. Install and run the offline checks

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-local.txt
python shared/check_inputs.py oracle/raw/source
python -m unittest discover -s tests -v
python python/runner/run.py --folder tests/sample --work work/local-pilot --batch sample_v1
python python/runner/run.py --folder tests/sample --work work/local-pilot --batch sample_v1
```

On Windows, create the environment with `py -3 -m venv .venv` and activate it with `.venv\\Scripts\\Activate.ps1`. VS Code also has **RetailX - Offline pilot** and **RetailX - Offline October** tasks. Select the environment first.

Expect two sales and 280.00 on the first run in a clean directory. The second run should log replay and zero additions. Inspect `work/local-pilot/sample_v1/`. Use a fresh work directory for a fresh test. An existing database retains its file registry.

## 2. Run October separately

```sh
python python/runner/run.py --folder oracle/raw/source --work work/full --batch oct26_v1
```

Plan for roughly 1 GB free space. All local outputs stay under work/. The database contains source records and customer data. Keep it private. An input folder is one complete delivery and the writer runs serially. A changed delivery with an existing ID, repeated file content within one delivery or a mixed new/replayed folder stops before loading. Isolate new files under a new batch ID. A changed CSV header quarantines every affected record. Process a single October baseline, then its dated update before applying sales. The calendar is October 2026.

| Output inside the batch folder | How to use it |
|---|---|
| profile.json | Check filenames, SHA-256 values, sizes, row counts, field types, null rates and within-file repeated IDs. |
| issues.json and quality.md | Review primary exclusion reasons and overlapping diagnostics. |
| balance.json | Verify source = accepted + rejected + quarantined per file. |
| events.parquet | Flattened intermediate including a parse error column. Final event decisions are in the database. |
| report_01.csv through report_10.csv | Inspect the ten analytics results in challenge order. They cover the warehouse, while the reconciliation and export cover one batch. |
| sales.parquet | Sales IDs and exact two-decimal net amounts for a future Athena check. |
| result.json and release.json | Confirm the commit and approved-for-checking totals. Ignore incomplete output folders after a failure. No upload occurs. |

## 3. Handoffs on five computers

| Member | Files | Next verification |
|---|---|---|
| M1 | [runner](../python/runner/run.py), [raw loader](../python/ingestion/load_raw.py), [profiler](../python/profiling/profile_inputs.py), [reconciliation](../reconciliation/balance.py) | Run the pilot twice. Send M2 and M4 per-file counts and M5 the manifest format. |
| M2 | [Oracle validation](../oracle/validation/classify.sql), [PL/SQL](../oracle/plsql/04_validate.sql) | Test in a new Oracle schema. Review rx_rejects and the first failure code for each row. |
| M3 | [event parser](../aws/glue/pyspark/flatten_events.py), [activity SQL](../oracle/warehouse/activity/08_activity.sql) | Run the Spark pilot below, confirm Android and test-app, then check event IDs and all 20,000 lines. |
| M4 | [product history](../oracle/warehouse/scd2/06_products.sql), [facts](../oracle/warehouse/facts/07_facts.sql), [reports](../oracle/analytics/analytical_queries.sql) | Verify the midnight change, then capture actual Oracle plans with [the tuning worksheet](../oracle/analytics/tune_no_sales.sql). |
| M5 | [upload planner](../aws/s3/upload_raw.py), [cloud preparation](../aws/cloudwatch/monitoring.md) | Run the dry run below. Review policy placeholders and state machine locally. No live deployment in Phase 3. |

## 4. Verify native engines independently and together

Install PySpark with a compatible Java runtime, for example Java 17 and Python 3.11 with PySpark 4.0.1. Spark needs local loopback sockets. M3 can run the Spark test without Oracle.

```sh
python -m pip install pyspark==4.0.1
python python/runner/run.py --events spark --folder tests/sample --work work/spark-pilot --batch spark_pilot
```

M2 supplies an accessible Oracle service and an empty development schema with table, view and procedure creation privileges and tablespace quota. Set ORACLE_DSN and ORACLE_USER locally. The runner prompts for a password. The --init option executes DDL with implicit commits, so use it only once per empty schema. The default Oracle connection uses a standard DSN. An online worksheet alone is insufficient.

```sh
python python/runner/run.py --oracle --init --events spark --folder tests/sample --work work/native --batch native_pilot
python python/runner/run.py --oracle --events spark --folder tests/sample --work work/native --batch native_pilot
```

To isolate Oracle, omit --events spark in a separate test schema. Use another clean schema for the full delivery. Do not reuse a previously processed batch to test a different engine because replay deliberately skips processing. The Oracle loader uses bound inserts, SQL staging and checks, PL/SQL conversions and a file-count assertion. SQLite registers equivalent conversion functions for local checks. Oracle uses NUMBER. Offline monetary totals are reconciled by adding integer cents. The accepted net can differ from the unrounded calculation by up to half a cent.

## 5. Prepare the AWS handoff locally

```sh
python aws/s3/upload_raw.py tests/sample --batch sample_v1
```

The command prints nine planned objects. Leave --apply off. During the later cloud phase, register the sales partition before triggering the release check. The handler processes the committed release manifest. The local state machine template covers Athena verification and approval only. Glue execution, infrastructure deployment, IAM setup and end-to-end AWS testing remain separate cloud tasks.
