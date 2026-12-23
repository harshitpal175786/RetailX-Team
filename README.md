# RetailX | Team workspace

The October pipeline processed 384,160 source records locally and generated ten reports using SQLite. Native Spark verified all 20,000 customer activity events ([Spark verification](docs/wp5/spark.json)), and live Oracle and AWS execution evidence is included below.

**Live execution evidence & reports:**
- [WP1 Profiling Outputs](wp1_output/) · [WP2 Oracle Ingestion](wp2_output/) · [WP3 Warehouse & SCD2](wp3_ouptput/) · [WP4 SQL Queries & Plans](wp4_output/)
- [WP5 Spark & Unit Tests](wp5_output/) · [WP6 AWS Glue & Lambda](wp6_output/) ([CloudWatch & AWS Evidence](aws/cloudwatch/WP6_EVIDENCE.md)) · [WP7 Reliability](wp7_output/)
- [Architecture Diagram](docs/RETAILX_Architecture_Diagram.png) · [Architecture Report (PDF)](docs/RETAILX_Architecture_Report.pdf) · [Project Flow (PDF)](docs/RETAILX_Project_Flow_Updated.pdf)

**[WP4 SQL analytics and tuning](docs/wp4/README.md)** · **[WP5 Python and Spark checks](docs/wp5/README.md)**

**[WP2 Oracle setup and offline checks](docs/wp2/README.md)**

**[WP1 investigation](docs/wp1/README.md)** · [Field lineage](docs/wp1/lineage.md) · [File inventory](docs/wp1/inventory.csv) · [Column profiles](docs/wp1/columns.csv)

**[Phase 3 local setup and commands](docs/phase3.md)** · [Verified offline results](docs/evidence/phase3.md)

The offline runner processes local CSV and JSONL files through staging, warehouse loading, reconciliation and ten reports. It runs without AWS. Oracle and PySpark modes need separate native verification. Use the instructions below for team ownership and the later cloud architecture.

## Run from VS Code

Open this repository as the workspace. Follow [S3 and Oracle setup](docs/vscode.md) to run the read-only connection test. VS Code runs the Python client and SQL worksheets. The Oracle server runs SQL and PL/SQL. M1 reads from the private S3 bucket and connects to Oracle independently.

## Start here

**[Five-person walkthrough](docs/start-here.md)** covers the first 20 minutes, branches, files to create, review order and pilot checks.

1. Clone the team repository. Create a branch for your task, for example `git switch -c m3/flatten-events`.
2. Read the [six timed phases](docs/phases.md), [data contract](shared/contract.md) and [sample expectations](tests/README.md). Start on the nine files in `tests/sample/` in a disposable environment.
3. Install `requirements-local.txt` in your environment. Run `python3 -m unittest discover -s tests` to check the starter. On Windows substitute `py -3` for `python3`. Run `python3 shared/check_inputs.py oracle/raw/source` to verify all 38 bundled challenge files.
4. Stage only your own changes, inspect `git diff --cached`, commit and run `git push -u origin HEAD`. Open a pull request and record the test result. Ask the receiving member to review it.
5. After merge, return to a clean working tree. Run `git switch main` and `git pull --ff-only origin main`. Create a fresh branch for the next task.

## Where the files live

The [original October challenge inputs](oracle/raw/source/) are 37 CSV files and one JSONL file. Every clone contains the same files. Use this folder as the source for initial profiling and S3 upload. Keep the supplied filenames, including the invalid date. Never edit these files. Keep the [synthetic pilot](tests/sample/) separate and use a different batch ID and S3 prefix for each run.

## Folder ownership

| Member | Start in | Responsibility |
|---|---|---|
| M1 | [Python](python/runner/), [profiling](python/profiling/), [ingestion](python/ingestion/), [reconciliation](reconciliation/) | Integrate the batch, coordinate exchange with M5 and record results. |
| M2 | [Oracle](oracle/) | Own the raw, staging, validation, reject and PL/SQL folders. Hand accepted rows to M4. |
| M3 | [Glue and PySpark](aws/glue/pyspark/), [activity](oracle/warehouse/activity/) | Flatten JSONL, preserve failures and supply activity fact SQL. |
| M4 | [Warehouse](oracle/warehouse/), [Oracle analytics](oracle/analytics/) | Own dimensions, facts, product history and ten analytical queries. |
| M5 | [AWS](aws/), [exchange](exchange/) | Manage S3, Glue Catalog, Athena, Lambda, Step Functions and CloudWatch. Coordinate connectivity with M2. |

## Daily data flow

```mermaid
flowchart TD
  A[Original source files] --> B[S3 raw landing]
  B --> C[Python and Pandas profiling]
  C --> D[Manifest and ingestion]
  D --> E[Oracle raw and staging]
  E --> F[PL/SQL validation]
  F --> G[Rejects and quarantine]
  F --> H[Warehouse and product history]
  H --> I[Oracle analytics]
  D --> J[Glue and PySpark]
  J --> K[Processed Parquet on S3]
  K --> L[Glue Catalog and Athena]
  J --> X[Verified JDBC or controlled S3 exchange]
  X --> E
  H --> Y[Committed export]
  Y --> K
  I --> R[Reconcile rows, revenue and keys]
  G --> R
  L --> R
  R -->|Pass| P[Approved reports and evidence]
  R -->|Fail| Q[Keep prior approval and retry]
  T[Lambda and Step Functions] --> D
  T --> M[CloudWatch logs and alarms]
```

## Implementation order

| Step | Where to work | Completion check |
|---|---|---|
| 1. Profile locally | [Python profiling](python/profiling/) | Record schema, count, nulls, duplicates and anomalies. |
| 2. Land original files | [S3](aws/s3/) | Keep bytes unchanged and record the batch and file IDs. |
| 3. Set up Oracle | [Raw tables](oracle/raw/), [staging](oracle/staging/) | Trace a record back to its file and row number. |
| 4. Test exchange | [Connectivity decision](exchange/) | Prove the chosen route with the synthetic pilot. |
| 5. Validate and transform | [Validation](oracle/validation/), [rejects](oracle/rejects/), [PL/SQL](oracle/plsql/), [Spark](aws/glue/pyspark/) | Account for every row once, including parse errors. |
| 6. Build warehouse and cloud tables | [Dimensions](oracle/warehouse/dimensions/), [facts](oracle/warehouse/facts/), [SCD2](oracle/warehouse/scd2/), [catalog](aws/glue/catalog/) | Check the midnight boundary on 16 October. |
| 7. Query and compare | [Oracle](oracle/analytics/), [Athena](aws/athena/), [reconciliation](reconciliation/), [tests](tests/) | Compare counts and net totals, then replay the batch. |
| 8. Automate and submit | [Lambda](aws/lambda/), [Step Functions](aws/step_functions/), [CloudWatch](aws/cloudwatch/), [evidence](docs/evidence/) | Demonstrate a failure, successful recovery and unchanged prior results. |

Development starts with local profiling. The scheduled workflow archives original files in S3 before profiling. Use [controlled S3 exchange](exchange/) unless a Glue-to-Oracle connection has passed a real test.

Use individual credentials. Only the original challenge dataset is bundled. Keep the repository private. Do not commit additional exports, secrets, wallets, private logs or raw reject payloads. The published challenge lists teams of three or four. Confirm the fifth participant with the organizer.
