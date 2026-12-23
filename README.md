# RETAILX Data Engineering

An end-to-end Oracle warehouse and AWS data lake pipeline for retail CSV and JSONL files. Both workstreams share batch identity and reconcile their outputs.

## Architecture

![RETAILX data platform architecture](docs/RETAILX_Architecture_Diagram.png)

```mermaid
flowchart TD
  A[Source files: retail CSV and activity JSONL] --> B[Amazon S3 raw]

  subgraph OW[Oracle warehouse]
    C[Python ingestion] --> D[Oracle PL/SQL quality]
    D --> E[Oracle warehouse: dimensions, SCD2 and fact_sales]
    E --> F[SQL analytics and S3 sales export]
  end

  subgraph AL[AWS data lake]
    G[AWS Glue / PySpark activity transformation] --> H[S3 processed activity Parquet]
    H --> I[Glue Data Catalog]
    I --> J[Amazon Athena]
  end

  B --> C
  B --> G
  F -. Committed sales Parquet in S3 .-> I
  J --> K[Step Functions and Lambda verification]
  K --> L[CloudWatch execution logs]
```

Python ingestion lands the batch in Oracle. PL/SQL routes records into typed
staging, rejects or duplicate quarantine. The warehouse maintains product
history and sales facts. Glue independently flattens and classifies activity
records. Step Functions runs the Glue job and invokes Lambda to verify Athena
sales totals against the Oracle export manifest.

The supplied workflow uses S3 exchange. A direct Glue-to-Oracle JDBC route
requires a separately verified reachable endpoint. The current workflow
verifies candidate data and does not automatically approve a reporting release.

## Architecture Deliverables

- [Architecture and technology stack report](docs/RETAILX_Architecture_Report.pdf)
- [Architecture diagram](docs/RETAILX_Architecture_Diagram.png)
- [Report generator](docs/build_architecture_report.py)

## Grain and Assumptions

- **Sales** — One accepted transaction ID per fact row.
- **Product** — One version per product and effective start, with a half-open
  validity interval. The baseline begins at 1900-01-01 because no earlier
  effective date is supplied. Updates begin at India-local midnight.
- **Customer** — A missing customer uses dimension key 0. Known unmatched
  references are rejected during validation.
- **Amounts** — Oracle NUMBER and Parquet decimal values preserve two-decimal
  sales amounts. Compare count and net exactly.
- **Inventory** — Movements are signed. Absolute on-hand needs an authoritative
  opening balance. The analytics report marks missing openings explicitly.
- **Identity** — File SHA-256, batch ID and source row identify landed records.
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
source files and submission evidence.

## Run Order

Run from the repository root. Use a disposable schema for the synthetic pilot.
DDL commits implicitly. Install each schema once and inspect errors before
continuing. Do not rerun table creation over existing objects.

| Order | Work package | Files and action |
|---|---|---|
| 1 | WP1 | Run `python python/profiling/wp1_profiling.py`. Review reports under `wp1_output/`. |
| 2 | WP2 | Run [install_wp2.sql](oracle/install_wp2.sql) as a SQL script. Load the sample, then the full batch. |
| 3 | WP3 | Run [install_wp3.sql](oracle/install_wp3.sql) once. Load the warehouse and verify history and revenue. |
| 4 | WP4 | Run [01_reports.sql](oracle/analytics/01_reports.sql). Follow the [tuning runbook](oracle/analytics/WP4_RUNBOOK.md). |
| 5 | WP5 | Run tests, the parameterized runner and PySpark transformation. See [WP5](python/runner/WP5_RUNBOOK.md). |
| 6 | WP6 | Follow [WP6](aws/WP6_RUNBOOK.md) for S3, Glue, Catalog, Athena and Step Functions. |
| 7 | WP7 | Follow [WP7](python/runner/WP7_RUNBOOK.md) for schema changes, duplicate batches and reconciliation. |
| 8 | WP8 | Collect evidence and prepare individual [viva notes](docs/viva.md). |

For SQL clients without nested script support, run the included files in the
order shown in each installer. Verify package status before loading.

## Pilot and Full Batch

### Run Unit Tests

```powershell
python -m unittest discover -s tests -v
```

### Run Sample Batch

```powershell
python -m python.runner.run_pipeline --root tests/sample --batch sample_v1 --execute --warehouse
```

### Run Full Batch

```powershell
python -m python.runner.run_pipeline --root data/raw --batch oct26_v1 --execute --warehouse
```

The runner commits raw landing before validation. Validation and warehouse
changes share a transaction. A failed reconciliation rolls back derived
changes. Keep sample and full batches separate. Use the same batch ID for an
identical retry.

The optional WP7 gate holds closed-batch replays before opening Oracle.

## Oracle Verification

Run [04_reconciliation.sql](oracle/validation/04_reconciliation.sql) with
the desired batch ID.

Run [03_verify.sql](oracle/warehouse/validation/03_verify.sql)
with the same batch.

Check file-level differences, fact count, net revenue and product validity
intervals.

### WP2 Previously Reported Results

| Classification | Records |
|---|---:|
| Source count | 384,160 |
| Accepted | 382,031 |
| Rejected | 1,634 |
| Duplicate quarantined | 495 |
| Difference | 0 |

**Reconciliation**

```text
384,160 = 382,031 + 1,634 + 495
```

### WP3 Previously Reported Results

| Source | Sales count | Net revenue |
|---|---:|---:|
| STAGING | 299,055 | 2,141,334,875.63 |
| FACT | 299,055 | 2,141,334,875.63 |
| Difference | 0 | 0.00 |

## Cloud Execution

The AWS runbook gives the catalog DDL, Glue job arguments, workflow rendering
and controlled mismatch test.

Use the actual bucket and deployed function/job names. The raw publisher is
optional when files already exist in the required layout.

Follow [WP6 Runbook](aws/WP6_RUNBOOK.md).

### AWS Components

| Component | Purpose |
|---|---|
| Amazon S3 | Raw and processed data storage |
| AWS Glue PySpark | Flatten, validate and transform data |
| Glue Data Catalog | Dataset metadata and partitions |
| Amazon Athena | Query curated Parquet data |
| AWS Lambda | Workflow verification and S3 event processing |
| AWS Step Functions | Workflow orchestration |
| Amazon CloudWatch | Execution logs and monitoring |

### WP6 Evidence

- S3 raw and processed folders
- Glue successful job run
- Glue Catalog tables
- Athena query results
- Lambda execution logs
- CloudWatch logs
- Successful workflow execution
- Controlled failure and recovery
- Cost and cleanup evidence

Save actual execution IDs and logs. Cloud deployment is not implied
by the presence of scripts.

## Technology Stack

| Technology | Usage |
|---|---|
| Python | Ingestion, profiling and orchestration |
| Pandas | Data profiling |
| Oracle Database | Relational warehouse |
| SQL | Analytics and reconciliation |
| PL/SQL | Database-side validation |
| PySpark | Distributed transformations |
| Parquet | Curated columnar storage |
| AWS S3 | Data lake storage |
| AWS Glue | ETL and catalog |
| Athena | Cloud analytics |
| Lambda | Event processing |
| Step Functions | Workflow orchestration |
| CloudWatch | Logging |
| VS Code | Development environment |
| unittest | Unit testing |

## Evidence and Ownership

See the [evidence index](docs/evidence/README.md) and
[viva guide](docs/viva.md).

Keep private data, credentials and raw reject payloads out of submitted logs.
Each member should verify their contribution and explain a trade-off.

## Work Package Summary

| Work Package | Description |
|---|---|
| WP1 | Data profiling |
| WP2 | Oracle ingestion and quality controls |
| WP3 | Warehouse and historical correctness |
| WP4 | Advanced SQL analytics |
| WP5 | Python and PySpark engineering |
| WP6 | AWS deployment and orchestration |
| WP7 | Reliability, reconciliation and incident response |
| WP8 | Documentation and viva |

## Project Outcome

The project provides a retail data engineering pipeline with:

- Immutable raw landing
- Typed staging and validation
- Reject and duplicate quarantine
- Dimensional warehouse
- Product SCD Type 2 history
- Advanced SQL analytics
- Python unit tests
- PySpark transformations
- Curated S3 Parquet datasets
- Athena analytics
- Cloud workflow monitoring
- Batch reconciliation and recovery checks
