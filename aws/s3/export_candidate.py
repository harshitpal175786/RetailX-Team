"""Export a committed Oracle sales batch to a candidate Parquet partition."""
import argparse
from decimal import Decimal
import getpass
import hashlib
import io
import json
import os
import re


def put_once(s3, bucket, key, body):
    from botocore.exceptions import ClientError
    digest = hashlib.sha256(body).hexdigest()
    try:
        s3.put_object(Bucket=bucket, Key=key, Body=body, Metadata={"sha256": digest}, IfNoneMatch="*")
    except ClientError as exc:
        if exc.response["ResponseMetadata"]["HTTPStatusCode"] != 412:
            raise
        if s3.head_object(Bucket=bucket, Key=key).get("Metadata", {}).get("sha256") != digest:
            raise ValueError("Existing export differs") from exc


def main():
    import boto3
    import oracledb
    import pyarrow as pa
    import pyarrow.parquet as pq
    p = argparse.ArgumentParser()
    p.add_argument("--bucket", required=True)
    p.add_argument("--batch", required=True)
    a = p.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_]{1,100}", a.batch):
        p.error("Invalid batch ID")
    password = os.getenv("ORACLE_PASSWORD") or getpass.getpass("Oracle password: ")
    schema = pa.schema([("transaction_id", pa.string()), ("date_key", pa.int64()),
                        ("store_key", pa.int64()), ("product_key", pa.int64()),
                        ("net_amount", pa.decimal128(16, 2))])
    buffer = io.BytesIO()
    count, total = 0, Decimal("0.00")
    with oracledb.connect(user=os.environ["ORACLE_USER"], password=password,
                          dsn=os.environ["ORACLE_DSN"]) as conn, conn.cursor() as cur:
        cur.execute("""SELECT COUNT(*), TO_CHAR(NVL(SUM(net_amount),0),
          'FM9999999999999999999999999990D00','NLS_NUMERIC_CHARACTERS=''.,''')
          FROM fact_sales WHERE batch_id=:b""", b=a.batch)
        expected_count, expected_net = cur.fetchone()
        if not expected_count:
            raise ValueError("Empty batch")
        cur.execute("""SELECT transaction_id,date_key,store_key,product_key,
          TO_CHAR(net_amount,'FM99999999999990D00','NLS_NUMERIC_CHARACTERS=''.,''')
          FROM fact_sales WHERE batch_id=:b ORDER BY transaction_id""", b=a.batch)
        with pq.ParquetWriter(buffer, schema) as writer:
            while rows := cur.fetchmany(5000):
                values = []
                for tx, day, store, product, net in rows:
                    amount = Decimal(net)
                    values.append(dict(transaction_id=tx, date_key=int(day), store_key=int(store),
                                       product_key=int(product), net_amount=amount))
                    count += 1
                    total += amount
                writer.write_table(pa.Table.from_pylist(values, schema=schema))
    if count != expected_count or total != Decimal(expected_net):
        raise ValueError("Oracle export reconciliation failed")
    s3 = boto3.client("s3")
    prefix = f"curated/sales/batch_id={a.batch}/"
    put_once(s3, a.bucket, prefix + "sales.parquet", buffer.getvalue())
    manifest = {"batch_id": a.batch, "dataset": "sales", "schema_version": "v1",
                "partition_uri": f"s3://{a.bucket}/{prefix}",
                "expected_count": count, "expected_net": str(total)}
    put_once(s3, a.bucket, f"manifests/candidate/{a.batch}.json",
             json.dumps(manifest, sort_keys=True).encode())
    print(json.dumps({"event": "candidate_exported", "batch_id": a.batch, "records": count}))


if __name__ == "__main__":
    main()
