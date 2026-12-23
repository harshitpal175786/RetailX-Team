# RETAILX WP6

The project flow has two parallel workstreams. Oracle validates and models
relational sales; Glue flattens and checks activity JSONL, writes Parquet,
and exposes accepted data through the Glue Catalog and Athena. The S3 sales
exchange exports committed Oracle facts for independent reconciliation.
No Oracle JDBC connection from Glue is assumed.

## 1. Raw data

Use the existing raw bucket when available. The supplied publisher creates
`raw/entity=ENTITY/file_id=SHA256/FILENAME` without changing source bytes.
Only run it if this layout is needed and the data has not already been published.
From the repository root:

```powershell
python -m pip install boto3 oracledb pyarrow
python -m aws.s3.publish_raw --root data/raw --bucket YOUR_BUCKET --batch oct26_v1
```

If the existing activity objects use another layout, the Glue job's file ID
extraction must be adapted to the actual manifest before running it.

## 2. Oracle exchange

After WP3 commits, export the batch from the project schema. Set ORACLE_DSN
and ORACLE_USER in your local terminal. The script prompts for the password.

```powershell
python -m aws.s3.export_candidate --bucket YOUR_BUCKET --batch oct26_v1
```

The exporter compares count and decimal net before publishing the candidate
Parquet and manifest. It does not publish rejected raw records.

## 3. Glue and catalog

Create a Glue 5 Spark job using [curate_activity.py](glue/pyspark/curate_activity.py).
Use these job arguments, replacing the bucket.

```text
--INPUT_PATH  s3://YOUR_BUCKET/raw/entity=customer_activity/
--OUTPUT_PATH s3://YOUR_BUCKET/processed/customer_activity/batch_id=oct26_v1/
--BATCH_ID    oct26_v1
```

The job checks required event ID, timestamp and event type, and separates
invalid records from duplicate/conflicting valid events. It reconciles input
and output counts. Outputs are accepted, rejected and quarantine Parquet.
It uses content hashes to compare copies. Identical lines in the same file
are indistinguishable in the output. Oracle remains authoritative for
relational references.

In Athena, replace BUCKET and run [01_catalog.sql](glue/catalog/01_catalog.sql)
and [02_activity_catalog.sql](glue/catalog/02_activity_catalog.sql). Register
the two partitions with the example ALTER statements after their outputs exist.
Run [verify_sales.sql](athena/verify_sales.sql),
[activity_analytics.sql](athena/activity_analytics.sql) and
[quarter_revenue.sql](athena/quarter_revenue.sql).

## 4. Orchestration

Deploy [verify_handler.py](lambda/verify_handler.py) as a Lambda function with
handler `verify_handler.lambda_handler`. Render the Standard state machine:

```powershell
python aws/step_functions/render_definition.py --lambda-arn YOUR_LAMBDA_ARN --output work/lake_pipeline.json
```

Use the rendered JSON as the Step Functions definition. Enable execution
logging to a CloudWatch log group in the workflow settings. Use the deployed
Glue job name and actual candidate manifest values in the execution input:

```json
{
  "run_glue": true,
  "glue_job_name": "retailx-curate-activity",
  "activity_input": "s3://YOUR_BUCKET/raw/entity=customer_activity/",
  "activity_output": "s3://YOUR_BUCKET/processed/customer_activity/batch_id=oct26_v1/",
  "manifest": {
    "batch_id": "oct26_v1",
    "expected_count": 299055,
    "expected_net": "2141334875.63"
  },
  "result_location": "s3://YOUR_BUCKET/athena-results/"
}
```

The workflow runs Glue, queries the registered sales partition and compares
Athena totals with the manifest. Register the sales partition before starting.
For an already completed Glue output, set `run_glue` to false on verification
retries. The Glue job refuses to overwrite an existing output. For a partial
failed write, choose a fresh output location and register the successful one.
This workflow verifies data. Approval and release remain separate steps.

## 5. Evidence and controlled recovery

Use a test batch and deliberately change only the expected count in a separate
execution. The comparison should fail at Mismatch. Restore the original count
and rerun with `run_glue=false` to demonstrate recovery without rewriting data.
Save execution IDs, status, comparison events, Glue counts, Athena query ID and
bytes scanned in [WP6_EVIDENCE.md](cloudwatch/WP6_EVIDENCE.md).

Record query costs, log retention and the cleanup outcome. Keep source data
and required evidence. Obtain the account-specific IAM rationale from the
responsible administrator. No live deployment, query or cleanup is performed
by this runbook.

The optional [CloudWatch alarm template](cloudwatch/workflow_alarm.json)
tracks failed executions for the supplied state machine ARN. It creates an
alarm state without a notification destination. Record the observed alarm
state during the controlled failure.
