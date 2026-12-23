"""Publish unchanged files using dataset and SHA-256 prefixes."""
import argparse
import hashlib
import json
from pathlib import Path
from python.ingestion.load_raw import entity_for, parse_records


def main():
    import boto3
    from botocore.exceptions import ClientError
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    p.add_argument("--bucket", required=True)
    p.add_argument("--batch", required=True)
    a = p.parse_args()
    root = Path(a.root)
    if not root.is_dir():
        p.error("Source directory missing")
    files = sorted(x for x in root.rglob("*") if x.is_file() and x.suffix.lower() in (".csv", ".jsonl"))
    if not files:
        p.error("No source files")
    s3 = boto3.client("s3")
    entries = []
    for path in files:
        entity = entity_for(path.name)
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        key = f"raw/entity={entity}/file_id={digest}/{path.name}"
        schema_error, records = parse_records(entity, raw)
        entries.append({"batch_id": a.batch, "dataset": entity, "file_id": digest,
                        "filename": path.name, "raw_uri": f"s3://{a.bucket}/{key}",
                        "source_count": len(records), "schema_version": "v1",
                        "schema_error": schema_error})
        try:
            s3.put_object(Bucket=a.bucket, Key=key, Body=raw, Metadata={"sha256": digest}, IfNoneMatch="*")
        except ClientError as exc:
            if exc.response["ResponseMetadata"]["HTTPStatusCode"] != 412:
                raise
            if s3.head_object(Bucket=a.bucket, Key=key).get("Metadata", {}).get("sha256") != digest:
                raise ValueError("Existing file identity differs") from exc
    manifest = json.dumps(entries, sort_keys=True).encode()
    digest = hashlib.sha256(manifest).hexdigest()
    key = f"manifests/raw/{a.batch}.json"
    try:
        s3.put_object(Bucket=a.bucket, Key=key, Body=manifest, Metadata={"sha256": digest}, IfNoneMatch="*")
    except ClientError as exc:
        if exc.response["ResponseMetadata"]["HTTPStatusCode"] != 412:
            raise
        if s3.head_object(Bucket=a.bucket, Key=key).get("Metadata", {}).get("sha256") != digest:
            raise ValueError("Existing batch manifest differs") from exc
    print(json.dumps({"event": "raw_available", "batch_id": a.batch, "files": len(files),
                      "records": sum(e["source_count"] for e in entries)}))


if __name__ == "__main__":
    main()
