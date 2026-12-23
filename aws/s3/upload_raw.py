"""Create an upload plan locally. Network operations require --apply."""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2] / "python/profiling"))
from profile_inputs import inputs, records


def plan(folder, batch):
    if not re.fullmatch("[A-Za-z0-9_-]{1,64}", batch):
        raise ValueError("Invalid batch")
    return [
        dict(
            filename=p.name,
            dataset=k,
            file_id=h,
            source_count=sum(1 for _ in records(p)),
            key=f"raw/{k}/batch_id={batch}/{h}/{p.name}",
        )
        for p, k, h in inputs(folder)
    ]


def upload(folder, batch, bucket, client):
    files = plan(folder, batch)
    from botocore.exceptions import ClientError

    for obj in files:
        with (folder / obj["filename"]).open("rb") as stream:
            try:
                client.put_object(
                    Bucket=bucket,
                    Key=obj["key"],
                    Body=stream,
                    IfNoneMatch="*",
                    Metadata={"sha256": obj["file_id"]},
                )
            except ClientError as err:
                if err.response["Error"]["Code"] != "PreconditionFailed":
                    raise
                existing = client.head_object(Bucket=bucket, Key=obj["key"])
                if existing["Metadata"].get("sha256") != obj["file_id"]:
                    raise ValueError("Different object exists at the same key") from err
    client.put_object(
        Bucket=bucket,
        Key=f"manifests/raw/{batch}.json",
        IfNoneMatch="*",
        Body=json.dumps(dict(batch_id=batch, files=files)).encode(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--bucket")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if args.apply:
        if not args.bucket:
            parser.error("Specify --bucket for a live upload")
        import boto3

        upload(args.folder, args.batch, args.bucket, boto3.client("s3"))
    else:
        print(json.dumps(plan(args.folder, args.batch), indent=2))
