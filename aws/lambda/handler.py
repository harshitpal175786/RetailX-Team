"""Phase 4 template. Trigger only on manifests/release/*.json, after Oracle commit."""

import json
import os
import re
from decimal import Decimal
from urllib.parse import unquote_plus

import boto3


def verify(expected, rows):
    if len(rows) != 2 or len(rows[1]["Data"]) != 2:
        raise ValueError("Expected one Athena aggregate row")
    count, net = (v["VarCharValue"] for v in rows[1]["Data"])
    if int(count) != expected["expected_count"] or Decimal(net) != Decimal(
        str(expected["expected_net"])
    ):
        raise ValueError("Oracle and Athena totals differ")
    return {"batch_id": expected["batch_id"], "verified": True}


def handler(event, context):
    bucket = os.environ["BUCKET"]
    if "query_id" in event:
        result = boto3.client("athena").get_query_results(
            QueryExecutionId=event["query_id"]
        )
        approval = verify(event["expected"], result["ResultSet"]["Rows"])
        boto3.client("s3").put_object(
            Bucket=bucket,
            Key=f"approved/{approval['batch_id']}.json",
            Body=json.dumps(approval).encode(),
        )
        return approval
    for record in event["Records"]:
        obj = record["s3"]
        key = unquote_plus(obj["object"]["key"])
        match = re.fullmatch(r"manifests/release/([A-Za-z0-9_-]{1,64})\.json", key)
        if obj["bucket"]["name"] != bucket or not match:
            raise ValueError("Unexpected release location")
        manifest = json.loads(
            boto3.client("s3").get_object(Bucket=bucket, Key=key)["Body"].read()
        )
        batch = match[1]
        if manifest["batch_id"] != batch:
            raise ValueError("Wrong manifest identity")
        expected = dict(
            batch_id=batch,
            expected_count=int(manifest["expected_count"]),
            expected_net=str(Decimal(str(manifest["expected_net"]))),
        )
        sfn = boto3.client("stepfunctions")
        try:
            sfn.start_execution(
                stateMachineArn=os.environ["WORKFLOW_ARN"],
                name=batch,
                input=json.dumps(expected, sort_keys=True),
            )
        except sfn.exceptions.ExecutionAlreadyExists:
            print(json.dumps({"batch": batch, "status": "duplicate_notification"}))
