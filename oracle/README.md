# M2 / oracle

Oracle client and an isolated development schema or local database. Write raw tables, typed staging, validation, rejects and audit procedures.

- [ ] 1. Confirm database access. Reserve a separate test schema and agree on raw and staging columns.
- [ ] 2. Create raw, staging, reject and audit tables. Validate the sample without waiting for the runner.
- [ ] 3. Check four sales rows. Accept two, reject zero quantity and quarantine one identical duplicate.
- [ ] 4. Load the original files and classify every record. Send outcome counts by file to M1 and M4.
- [ ] 5. Check that every file total equals accepted plus rejected plus quarantined rows.
- [ ] 6. Detect schema drift or a replay. Preserve raw evidence and report each affected row once.

See the [handoff contract](../shared/contract.md) and [sample targets](../tests/README.md).

M2 owns intake and validation. M4 owns warehouse and analytics SQL. M3 maintains the customer activity fact under warehouse/activity.
