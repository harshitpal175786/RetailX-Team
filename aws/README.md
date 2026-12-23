# M5 / aws

AWS access under an individual role and a separate test prefix. Deploy storage, access controls, verification workflow and monitoring.

- [ ] 1. Prepare the team account, roles, budget alert and private bucket. Give M1 only the access needed.
- [ ] 2. Create test partitions and the verification workflow using dummy totals of two sales and 280.00.
- [ ] 3. Test the sample export location and confirm the workflow can register it and query it.
- [ ] 4. Prepare private export paths and the release manifest checks. Keep reporting on approved batches.
- [ ] 5. Run Glue and Athena checks. Compare with Oracle, approve the batch and save CloudWatch logs.
- [ ] 6. Simulate a wrong count in a test manifest. Show blocked approval, then a safe retry and cleanup plan.

See the [handoff contract](../shared/contract.md) and [sample targets](../tests/README.md).

M3 owns Glue PySpark jobs. M5 owns catalog definitions and deployment. Start the workflow once per completed manifest. Coordinate the data exchange test with M2.
