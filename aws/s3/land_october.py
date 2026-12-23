"""Land the original October snapshot with a locally configured AWS profile."""
import hashlib
import json
import os
from pathlib import Path
import boto3
from botocore.exceptions import ClientError
from upload_raw import plan

ROOT = Path(__file__).resolve().parents[2]
BUCKET = "retailx-datawarehouse-2026"
ACCOUNT = "423276672776"
BATCH = "oct26_v1"
SOURCE = ROOT / "oracle/raw/source"


def land(client):
    files = plan(SOURCE, BATCH)
    reference = json.loads((ROOT / "shared/source_files.json").read_text())
    if {obj["filename"]: obj["file_id"] for obj in files} != {
        name: v["sha256"] for name, v in reference.items()
    } or sum(obj["source_count"] for obj in files) != 384160:
        raise ValueError("Source files differ from the original package")
    manifest = json.dumps(dict(batch_id=BATCH, files=files)).encode()
    created = 0
    for index, obj in enumerate(files + [None], 1):
        body = (SOURCE / obj["filename"]).read_bytes() if obj else manifest
        key = obj["key"] if obj else f"manifests/raw/{BATCH}.json"
        digest = hashlib.sha256(body).hexdigest()
        if obj and digest != obj["file_id"]:
            raise ValueError("File changed during upload")
        params = dict(Bucket=BUCKET, ExpectedBucketOwner=ACCOUNT, Key=key)
        try:
            client.put_object(**params, Body=body, IfNoneMatch="*", Metadata={"sha256":digest})
            created += 1
        except ClientError as exc:
            if exc.response["Error"]["Code"] not in ("PreconditionFailed", "412"):
                raise
        stream = client.get_object(**params)["Body"]
        try:
            if hashlib.sha256(stream.read()).hexdigest() != digest:
                raise ValueError(f"Remote content mismatch at {key}. Nothing overwritten.")
        finally:
            stream.close()
        print(f"{index}/39 verified {key}", flush=True)
    print(f"Verified 38 files and manifest. Created {created} objects.")
    return created


if __name__ == "__main__":
    session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE","retailx"))
    if session.client("sts").get_caller_identity()["Account"] != ACCOUNT:
        raise SystemExit("Wrong AWS account. No upload attempted.")
    land(session.client("s3"))
