# Evidence index

Store sanitized screenshots or logs here for submission. Use the actual
batch ID, date and execution ID where applicable. Do not include passwords,
raw customer records or raw reject payloads.

| Work package | Evidence to retain | Status |
|---|---|---|
| WP1 | Profiling summary and defect categories | Review local WP1 reports |
| WP2 | File reconciliation and reject reasons | Oracle output previously reviewed |
| WP3 | Fact/staging totals, SCD2 boundary and overlap checks | Oracle output previously reviewed |
| WP4 | Ten query results, before/after plans, inventory opening limitation | Query outputs previously reviewed; save actual plans and note missing openings |
| WP5 | Runner logs, Spark flattening output and unit tests | Local test log below; add full Spark output |
| WP6 | Glue run, Athena totals, Step Functions success/failure/recovery and CloudWatch events | Add actual cloud evidence after deployment |
| WP7 | Schema/duplicate HOLD reports and Oracle before/after totals | Local checkpoint summary below; add Oracle before/after evidence |
| WP8 | README and team viva contributions | [Viva guide](../viva.md) |

## Local logs

- [Unit tests](wp5_unit_tests.txt) — local test execution.
- [Full manifest dry run](wp5_manifest_dry_run.jsonl) — source inventory only.
- [Checkpoint summary](wp7_checkpoint_summary.json) — synthetic held inputs.

## Prior observed Oracle results

The shared reconciliation output for oct26_v1 showed 38 files, 384160 source
records, 382031 accepted, 1634 rejected and 495 quarantined. All file
differences were zero. The shared warehouse output showed 299055 sales and
2141334875.63 net in both staging and fact. Attach the actual before/after
outputs to demonstrate the checkpoint did not change committed data.

## Cloud evidence

Use the checklist in [WP6_EVIDENCE.md](../../aws/cloudwatch/WP6_EVIDENCE.md).
Capture the real Glue job status, Athena query ID and result, workflow
success, controlled mismatch and recovery, and CloudWatch logs. Record
cost and cleanup evidence and the administrator-reviewed IAM rationale.
Local scripts and templates do not establish that a cloud run occurred.
