"""Land unchanged source records in Oracle and optionally validate a batch."""
import argparse
import csv
import getpass
import hashlib
import io
import json
import logging
import os
from pathlib import Path, PurePosixPath

SCHEMAS = {
    "sales": "transaction_id transaction_ts store_id customer_id product_id quantity unit_price discount_pct payment_method channel gross_amount net_amount".split(),
    "customers": "customer_id customer_name city segment signup_date email".split(),
    "products": "product_id product_name category unit_cost list_price supplier_id".split(),
    "stores": "store_id store_name city region open_date".split(),
    "suppliers": "supplier_id supplier_name supplier_city risk_tier".split(),
    "inventory": "movement_id movement_ts store_id product_id movement_type quantity_delta reference_id".split(),
    "product_updates": "product_id product_name category unit_cost list_price supplier_id effective_from".split(),
}


def entity_for(name):
    if name == "customer_activity.jsonl":
        return "customer_activity"
    if name.startswith("sales_") and name.endswith(".csv"):
        return "sales"
    if name.startswith("products_update_") and name.endswith(".csv"):
        return "product_updates"
    for entity, filename in (("customers", "customers.csv"), ("products", "products.csv"),
                             ("stores", "stores.csv"), ("suppliers", "suppliers.csv"),
                             ("inventory", "inventory_movements.csv")):
        if name == filename:
            return entity
    raise ValueError(f"Unrecognized source filename: {name}")


def parse_records(entity, raw):
    """Return schema error and (record number, original text, fields, error) rows."""
    text = raw.decode("utf-8-sig")
    lines = text.splitlines(keepends=True)
    records = []
    schema_error = None
    if entity == "customer_activity":
        for row_no, line in enumerate(lines, 1):
            fields, error = None, None
            try:
                obj = json.loads(line)
                if not isinstance(obj, dict):
                    raise ValueError("Expected JSON object")
                if set(obj) - {"event_id", "event_ts", "customer_id", "event_type", "device", "context"}:
                    schema_error = "Unexpected JSON fields"
                device, context = obj.get("device") or {}, obj.get("context") or {}
                if not isinstance(device, dict) or not isinstance(context, dict):
                    raise ValueError("device and context must be objects")
                if set(device) - {"type", "os"} or set(context) - {"campaign", "source"}:
                    schema_error = "Unexpected nested JSON fields"
                fields = {k: obj.get(k) for k in ("event_id", "event_ts", "customer_id", "event_type")}
                fields.update(device_type=device.get("type"), device_os=device.get("os"),
                              campaign=context.get("campaign"), context_source=context.get("source"))
                if any(v is not None and not isinstance(v, str) for v in fields.values()):
                    raise ValueError("Event fields must be strings or null")
            except (ValueError, TypeError) as exc:
                fields, error = None, str(exc)[:1000]
            records.append((row_no, line, fields, error))
    else:
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        header = next(reader, [])
        if header != SCHEMAS[entity]:
            schema_error = "CSV header differs from schema v1"
        start = reader.line_num
        for row_no, values in enumerate(reader, 1):
            end = reader.line_num
            original = "".join(lines[start:end])
            start = end
            error = None if len(values) == len(header) else "CSV field count differs from header"
            fields = dict(zip(header, values)) if error is None and schema_error is None else None
            records.append((row_no, original, fields, error))
    return schema_error, records


def sources(root, bucket, prefix):
    if root:
        for path in sorted(Path(root).rglob("*")):
            if path.is_file() and path.suffix.lower() in (".csv", ".jsonl"):
                yield path.name, str(path.resolve()), path.read_bytes()
    else:
        import boto3
        client = boto3.client("s3")
        keys = []
        for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix):
            keys.extend(x["Key"] for x in page.get("Contents", [])
                        if x["Key"].endswith((".csv", ".jsonl")))
        for key in sorted(keys):
            body = client.get_object(Bucket=bucket, Key=key)["Body"]
            try:
                yield PurePosixPath(key).name, f"s3://{bucket}/{key}", body.read()
            finally:
                body.close()


def load_file(connection, batch, name, uri, raw):
    import oracledb
    entity = entity_for(name)
    file_id = hashlib.sha256(raw).hexdigest()
    schema_error, rows = parse_records(entity, raw)
    with connection.cursor() as cur:
        cur.execute("""SELECT file_id, source_count FROM retailx_source_file
                       WHERE batch_id=:b AND entity=:e AND filename=:n""",
                    b=batch, e=entity, n=name)
        existing = cur.fetchall()
        if existing:
            if existing != [(file_id, len(rows))]:
                raise ValueError(f"Changed file in existing batch: {name}")
            logging.getLogger(__name__).info("file_reused", extra={"entity": entity, "records": len(rows)})
            return False
        cur.execute("""INSERT INTO retailx_source_file
                       (batch_id,entity,file_id,filename,source_uri,source_count,schema_version,schema_error)
                       VALUES (:b,:e,:f,:n,:u,:c,'v1',:s)""",
                    b=batch, e=entity, f=file_id, n=name, u=uri, c=len(rows), s=schema_error)
        cur.setinputsizes(payload=oracledb.DB_TYPE_CLOB, parsed=oracledb.DB_TYPE_CLOB)
        sql = """INSERT INTO retailx_raw
                 (batch_id,entity,file_id,filename,row_no,raw_payload,parsed_json,row_hash,parse_error)
                 VALUES (:b,:e,:f,:n,:r,:payload,:parsed,:h,:err)"""
        for start in range(0, len(rows), 1000):
            binds = []
            for row_no, payload, fields, error in rows[start:start + 1000]:
                canonical = json.dumps(fields, sort_keys=True, ensure_ascii=False, separators=(",", ":")) if fields is not None else None
                digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest() if canonical else None
                binds.append(dict(b=batch, e=entity, f=file_id, n=name, r=row_no,
                                  payload=payload or "\n", parsed=canonical, h=digest, err=error))
            cur.executemany(sql, binds)
    logging.getLogger(__name__).info("file_landed", extra={"entity": entity, "records": len(rows)})
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--root", help="Local raw folder or synthetic sample folder")
    source.add_argument("--bucket", help="S3 bucket name")
    parser.add_argument("--prefix", default="raw/", help="S3 raw prefix")
    parser.add_argument("--batch", required=True)
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    if args.root and not Path(args.root).is_dir():
        parser.error("--root must be an existing directory")
    import oracledb
    dsn, user = os.environ["ORACLE_DSN"], os.environ["ORACLE_USER"]
    password = os.getenv("ORACLE_PASSWORD") or getpass.getpass("Oracle password: ")
    with oracledb.connect(user=user, password=password, dsn=dsn) as conn:
        try:
            inputs = list(sources(args.root, args.bucket, args.prefix))
            if not inputs:
                raise ValueError("No source files found")
            manifest = {(entity_for(name), name, hashlib.sha256(raw).hexdigest())
                        for name, uri, raw in inputs}
            if len(manifest) != len(inputs):
                raise ValueError("Repeated source file in input")
            with conn.cursor() as cur:
                cur.execute("SELECT entity, filename, file_id FROM retailx_source_file WHERE batch_id=:b",
                            b=args.batch)
                landed = set(cur.fetchall())
            if landed and landed != manifest:
                raise ValueError("Batch manifest differs from previously landed files; use a new batch ID")
            for name, uri, raw in inputs:
                load_file(conn, args.batch, name, uri, raw)
            conn.commit()
            if args.validate:
                with conn.cursor() as cur:
                    cur.callproc("retailx_quality.validate_batch", [args.batch])
                conn.commit()
                print("Validation committed")
        except Exception:
            conn.rollback()
            raise


if __name__ == "__main__":
    main()
