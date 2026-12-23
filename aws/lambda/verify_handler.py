"""Prepare a batch-scoped Athena query and compare its result to the manifest."""
from decimal import Decimal
import json
import re


def lambda_handler(event, context):
    if event["mode"] == "prepare":
        m = event["manifest"]
        batch = m["batch_id"]
        if not re.fullmatch(r"[A-Za-z0-9_]{1,100}", batch):
            raise ValueError("Invalid batch")
        net = Decimal(str(m["expected_net"]))
        count = m["expected_count"]
        if type(count) is not int or count < 0 or not net.is_finite() or net != net.quantize(Decimal(".01")):
            raise ValueError("Invalid totals")
        location = event["result_location"]
        if not re.fullmatch(r"s3://[a-z0-9][a-z0-9.-]+/[^\s]*", location):
            raise ValueError("Invalid result location")
        sql = ("SELECT COUNT(*) AS sales_count, COALESCE(SUM(net_amount), "
               "CAST(0 AS decimal(16,2))) AS net_revenue "
               f"FROM retailx_analytics.candidate_sales WHERE batch_id = '{batch}'")
        return {"batch_id": batch, "expected_count": count, "expected_net": str(net),
                "result_location": location, "sql": sql}
    if event["mode"] != "verify":
        raise ValueError("Unknown mode")
    import boto3
    rows = boto3.client("athena").get_query_results(
        QueryExecutionId=event["query_execution_id"], MaxResults=10)["ResultSet"]["Rows"]
    if len(rows) != 2:
        raise ValueError("Unexpected aggregate")
    values = [v["VarCharValue"] for v in rows[1]["Data"]]
    ok = int(values[0]) == event["expected_count"] and Decimal(values[1]) == Decimal(event["expected_net"])
    result = {"verified": ok, "observed_count": int(values[0]), "observed_net": values[1]}
    print(json.dumps({"event": "verification", "batch_id": event["batch_id"],
                      "query_execution_id": event["query_execution_id"], **result}))
    return result
