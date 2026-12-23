# RETAILX Data Engineering

## Architecture deliverables

- [Architecture and technology stack report](docs/RETAILX_Architecture_Report.pdf)
- [Architecture diagram](docs/RETAILX_Architecture_Diagram.png)
- [Report generator](docs/build_architecture_report.py)

An Oracle warehouse and AWS data lake pipeline for retail CSV and JSONL files.
The two workstreams share batch identity and reconcile their outputs.

## Architecture

```mermaid
flowchart TD
  A[Original CSV and JSONL] --> B[S3 raw]
  A --> C[Python and Pandas profiling]
  B --> D[Python Oracle landing]
  D --> E[PL/SQL validation]
  E --> F[Typed staging / rejects / quarantine]
  F --> G[Oracle dimensions, SCD2 and sales fact]
  G --> H[Oracle analytical SQL]
  G --> I[Committed sales export to S3 Parquet]
  B --> J[Glue PySpark activity transformation]
  J --> K[Processed activity Parquet]
  I --> L[Glue Catalog and Athena]
  K --> L
  L --> M[Step Functions verification]
  M --> N[CloudWatch execution logs]
  E --> O[Batch reconciliation]
  M --> O
```

The supplied workflow uses S3 exchange. A direct Glue-to-Oracle JDBC route
requires a separately verified reachable endpoint. The current workflow
verifies candidate data and does not automatically approve a reporting release.

## Grain and assumptions

- **Sales** — one accepted transaction ID per fact row.
- **Product** — one version per product and effective start, with a half-open
  validity interval. The baseline begins at 1900-01-01 because no earlier
  effective date is supplied. Updates begin at India-local midnight.
- **Customer** — a missing customer uses dimension key 0. Known unmatched
  references are rejected during validation.
- **Amounts** — Oracle NUMBER and Parquet decimal values preserve two-decimal
  sales amounts. Compare count and net exactly.
- **Inventory** — movements are signed. Absolute on-hand needs an authoritative
  opening balance. The analytics report marks missing openings explicitly.
- **Identity** — file SHA-256, batch ID and source row identify landed records.
  Preserve original files. Validate before deduplicating. Conflicting valid
  keys are quarantined.

## Setup

Open the project root in VS Code. Use Python 3.12, Oracle 19c or later, and
an Oracle project schema. SQL Developer or a worksheet supporting script
execution can run the SQL files. For Spark, use a compatible Java and PySpark
environment. Glue runs its own Spark environment.

```powershell
python -m pip install -r requirements.txt
python -m pip install -r python/ingestion/requirements.txt
python -m pip install pandas pyspark pyarrow
$env:ORACLE_DSN = "localhost:1521/FREEPDB1"
$env:ORACLE_USER = "PL_RETAIL"
```

Replace the example Oracle values with the project schema and service.
The Python loader prompts for the schema password. Keep credentials out of
source files and submission evidence. Use the team's approved AWS deployment
process for cloud access.

## Run order

Run from the repository root. Use a disposable schema for the synthetic pilot.
DDL commits implicitly. Install each schema once and inspect errors before
continuing. Do not rerun table creation over existing objects.

| Order | Work package | Files and action |
|---|---|---|
| 1 | WP1 | Run `python python/profiling/wp1_profiling.py`. Review the generated reports under `wp1_output/`. |
| 2 | WP2 | Run [install_wp2.sql](oracle/install_wp2.sql) as a SQL script. It includes landing, staging and quality SQL. Load the sample, then the full batch. |
| 3 | WP3 | Run [install_wp3.sql](oracle/install_wp3.sql) once. Call the warehouse package through the runner and verify history and revenue. |
| 4 | WP4 | Run [01_reports.sql](oracle/analytics/01_reports.sql). Follow the [tuning runbook](oracle/analytics/WP4_RUNBOOK.md) and record the opening-stock limitation. |
| 5 | WP5 | Run tests, the parameterized runner and the PySpark transformation. See [WP5](python/runner/WP5_RUNBOOK.md). |
| 6 | WP6 | Follow [WP6](aws/WP6_RUNBOOK.md) for S3 exchange, Glue, catalog, Athena and the Step Functions workflow. |
| 7 | WP7 | Follow [WP7](python/runner/WP7_RUNBOOK.md) for schema changes, duplicate batches and before/after reconciliation. |
| 8 | WP8 | Collect evidence and prepare each member's [viva notes](docs/viva.md). |

For SQL clients without nested script support, run the included files in the
order shown in each installer. Verify package status before loading.

### Pilot and full batch

```powershell
python -m unittest discover -s tests -v
python -m python.runner.run_pipeline --root tests/sample --batch sample_v1 --execute --warehouse
python -m python.runner.run_pipeline --root data/raw --batch oct26_v1 --execute --warehouse
```

The runner commits raw landing before validation. Validation and warehouse
changes share a transaction. A failed reconciliation rolls back derived
changes. Keep sample and full batches separate. Use the same batch ID for an
identical retry. The optional WP7 gate holds closed-batch replays before
opening Oracle.

### Verify Oracle

Run [04_reconciliation.sql](oracle/validation/04_reconciliation.sql) with
the desired batch ID. Run [03_verify.sql](oracle/warehouse/validation/03_verify.sql)
with the same batch. Check file-level differences, fact count, net revenue and
product validity intervals. For the original full batch, prior results showed
384,160 source rows, 382,031 accepted, 1,634 rejected and 495 quarantined.
Accepted sales totaled 299,055 and 2,141,334,875.63 net.

### Cloud execution

The AWS runbook gives the catalog DDL, Glue job arguments, workflow rendering
and controlled mismatch test. Use the actual bucket and deployed function/job
names. The raw publisher is optional when files already exist in the required
layout. Save actual execution IDs and logs. Cloud deployment is not implied
by the presence of scripts.

## Evidence and ownership

See the [evidence index](docs/evidence/README.md) and [viva guide](docs/viva.md).
Keep private data, credentials and raw reject payloads out of submitted logs.
Each member should verify their contribution and explain a trade-off.
