> This is the initial event timetable. For the local-first plan use [Phase 3](phase3.md). All live AWS actions move to Phase 4 or later.

# Team checklist

M1 tracks progress here or in the private team board. Each owner records the test outcome in their pull request.

## 1. 09:00–09:20 | Connect the five computers

- [ ] **M1** Confirm teammates can clone the private repository and verify that the integration machine can reach Oracle.
- [ ] **M2** Confirm database access. Reserve a separate test schema and agree on raw and staging columns.
- [ ] **M3** Confirm Java and PySpark work. Give M1 the runtime versions for the integration machine.
- [ ] **M4** Agree on keys with M2 and M3. Define product dates, unknown customer key 0 and fact grain.
- [ ] **M5** Prepare the team account, roles, budget alert and private bucket. Give M1 only the access needed.

**Checkpoint** — All five can clone the repo and read shared/contract.md. Review the folder ownership table in the [team README](../README.md).

## 2. 09:20–10:10 | Build independently with the sample

- [ ] **M1** Profile the 38 original files. Write manifest generation and start the runner using tests/sample.
- [ ] **M2** Create raw, staging, reject and audit tables. Validate the sample without waiting for the runner.
- [ ] **M3** Flatten the sample JSONL. Return one event with device_os Android and context_source test-app.
- [ ] **M4** Build dimensions with synthetic rows. Prepare the two product versions and the revenue query.
- [ ] **M5** Create test partitions and the verification workflow using dummy totals of two sales and 280.00.

**Checkpoint** — Each owner opens a pull request with a test result. Consumers review the interfaces.

## 3. 10:10–11:00 | Integrate the first sales load

- [ ] **M1** Merge the reviewed modules. Run the four reference files, the update and both sample sales files.
- [ ] **M2** Check four sales rows. Accept two, reject zero quantity and quarantine one identical duplicate.
- [ ] **M3** Run the parser on all event lines when authorized. Give M2 the parser output schema and counts.
- [ ] **M4** Load the two accepted sales. Confirm the category changes at midnight and revenue totals 280.00.
- [ ] **M5** Test [exchange](../exchange/) with M2. Verify the sample export and query it.

**Checkpoint** — M1 runs all nine sample files twice. Revenue stays at 280.00 and zero new facts appear on replay.

## 4. 11:00–12:40 | Run the full October delivery

- [ ] **M1** Pin one merged commit. Start the full batch in a clean integration schema. Record the batch ID.
- [ ] **M2** Load the original files and classify every record. Send outcome counts by file to M1 and M4.
- [ ] **M3** Integrate the Spark job and activity SQL. Account for 20,000 event lines, including failures.
- [ ] **M4** Load product history and facts. Compare accepted sales with fact totals. Run all ten reports.
- [ ] **M5** Prepare private export paths and the release manifest checks. Keep reporting on approved batches.

**Checkpoint** — By noon, check sales and stock. By 12:40, verify all event counts and the final Oracle commit.

## 5. 12:40–13:20 | Publish and prove the cloud totals

- [ ] **M1** Export only committed data. Write the export manifest to resume the waiting workflow for the same batch.
- [ ] **M2** Check that every file total equals accepted plus rejected plus quarantined rows.
- [ ] **M3** Check event counts and confirm that customer contact details and raw payloads stay out of exports.
- [ ] **M4** Give M5 the committed sales count and net amount. Save the query tuning evidence.
- [ ] **M5** Run Glue and Athena checks. Compare with Oracle, approve the batch and save CloudWatch logs.

**Checkpoint** — The Athena reporting view matches the committed Oracle batch. Save the execution ID.

## 6. 13:20–14:00 | Recover, freeze changes and demonstrate

- [ ] **M1** Log the incident, rerun the same input and compare totals. Record the final Git commit.
- [ ] **M2** Detect schema drift or a replay. Preserve raw evidence and report each affected row once.
- [ ] **M3** Verify no event was duplicated. Prepare one example showing nested fields before and after.
- [ ] **M4** Compare fact totals before and after retry. Show both historical versions of one product.
- [ ] **M5** Simulate a wrong count in a test manifest. Show blocked approval, then a safe retry and cleanup plan.

**Checkpoint** — At 13:40 freeze changes. Each member rehearses one minute. M1 prepares the final submission.
