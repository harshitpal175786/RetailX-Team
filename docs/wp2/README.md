# WP2 | Ingestion and quality controls

The dedicated `--wp2` run stops after landing, typed staging, classification and file reconciliation. It creates no warehouse tables and calls no AWS services. Use a **fresh, dedicated test schema** for the native Oracle trial. The attached [summary](wp2.json), [38 file balances](balance.json) and [reason counts](issues.json) are offline SQLite evidence. Oracle execution is pending.

| Input | Source | Raw | Staged | Accepted | Rejected | Quarantined |
|---|---:|---:|---:|---:|---:|---:|
| Synthetic pilot | 12 | 12 | 12 | 10 | 1 | 1 |
| October sales | 300,500 | 300,500 | 300,500 | 299,055 | 950 | 495 |
| Other October sources | 83,660 | 83,660 | 83,660 | 83,660 | 0 | 0 |
| Full October batch | 384,160 | 384,160 | 384,160 | 382,715 | 950 | 495 |

## Mac launcher

Open [Run-WP2-Oracle.command](../../Run-WP2-Oracle.command) from the repository after installing requirements-local.txt. Choose pilot, enter the service and dedicated empty test schema and type the password in the hidden terminal prompt. This creates database objects, loads the sample, replays it and checks the five evidence queries in one session. After a passing pilot, choose october in a separate empty schema. See work/wp2-native-pilot/sample_v1/native-evidence.json or work/wp2-native-october/oct26_v1/native-evidence.json for verified results.

## Native Oracle run in VS Code

1. Open RetailX-Team. Select a Python environment with `python -m pip install -r requirements-local.txt`. Ask the database owner for a dedicated development schema with CREATE SESSION, TABLE, VIEW, PROCEDURE and TRIGGER privileges and sufficient tablespace quota. DDL commits implicitly. Avoid shared production schemas.
2. In **Terminal → Run Task**, choose **RetailX - WP2 Oracle pilot - initialize empty schema**. Enter the DSN and username in the prompts. Type the password only into the local hidden terminal prompt. The client needs a reachable Oracle service and password authentication.
3. Expect 10 accepted, one rejected and one quarantined. Select **RetailX - WP2 Oracle pilot - run or replay** on the same schema. Confirm zero additions.
4. For all 38 files, choose **RetailX - WP2 Oracle October - initialize empty schema** with a separate empty schema. Use **run or replay** for retries after successful setup. Keep the test and actual deliveries separate.
5. Run [wp2_evidence.sql](../../oracle/validation/wp2_evidence.sql) in the connected Oracle worksheet. Confirm zero differences, equal source/raw/staged counts, zero missing payloads, valid PL/SQL objects and enabled triggers. Save sanitized evidence from the actual server. Native results go to work/wp2-oracle-October/oct26_v1/.

## Command-line alternative

Set ORACLE_USER and ORACLE_DSN locally before running. Omit --init after the first installation.

```sh
python python/runner/run.py --wp2 --oracle --init --folder tests/sample --work work/wp2-oracle-pilot --batch sample_v1
python python/runner/run.py --wp2 --oracle --folder tests/sample --work work/wp2-oracle-pilot --batch sample_v1
```

For the offline rehearsal omit both --oracle and --init and use a separate work directory such as work/wp2sample. Run `python -m unittest discover -s tests -v` for local regression checks.

## Controls

- rx_files holds filename, checksum identity, batch ID and ingestion timestamp. rx_landing joins this metadata to the payload and one-based source position. Database triggers block UPDATE and DELETE on both raw tables. Administrative DDL remains a schema-owner responsibility.
- rx_stage holds typed dates and numbers. [SQL validation](../../oracle/validation/classify.sql) applies the first failing rule before comparing valid duplicate candidates. Invalid rows are rejected. Schema drift, identical extra copies, competing valid versions and existing accepted keys are quarantined. A missing customer is allowed. The query classifies every row exactly once.
- rx_outcome persists the decision and reason code. rx_rejects exposes excluded rows with their original payload through a key join. Keep this view restricted. The October quarantine consists of 493 extra copies and two competing versions.
- rx_file_balance checks raw and staged counts and all three outcomes for each file. [PL/SQL](../../oracle/plsql/04_validate.sql) raises an error if a file does not balance. A failed transaction rolls back the new batch. A successful replay uses the file registry and inserts no records.
