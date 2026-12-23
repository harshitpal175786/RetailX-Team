# M3 / events

Java, Python and local PySpark. Use the synthetic JSONL first. Deliver the event parser and activity fact SQL. Record working runtime versions.

- [ ] 1. Confirm Java and PySpark work. Give M1 the runtime versions for the integration machine.
- [ ] 2. Flatten the sample JSONL. Return one event with device_os Android and context_source test-app.
- [ ] 3. Run the parser on all event lines when authorized. Give M2 the parser output schema and counts.
- [ ] 4. Integrate the Spark job and activity SQL. Account for 20,000 event lines, including failures.
- [ ] 5. Check event counts and confirm that customer contact details and raw payloads stay out of exports.
- [ ] 6. Verify no event was duplicated. Prepare one example showing nested fields before and after.

See the [handoff contract](../../../shared/contract.md) and [sample targets](../../../tests/README.md).

Develop locally and package the transformation for AWS Glue. Read unchanged JSONL from S3. Flatten, validate and deduplicate events into Parquet, recording rejected and duplicate outcomes separately. Preserve original line identity for Oracle exchange. Avoid counting the same decision twice.
