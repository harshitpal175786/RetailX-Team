"""Validate event flattening by input line. Only native Spark writes Spark evidence."""

import argparse
import json
import hashlib
from pathlib import Path
from collections import Counter

import pyarrow.parquet as pq
from run import ROOT, log
from flatten_events import flatten, parse


def compare(source, parquet):
    rows = pq.read_table(parquet).to_pylist()
    by_line = {row["row_no"]: row for row in rows}
    if len(by_line) != len(rows):
        raise ValueError("Duplicate line identities")
    ids = Counter()
    errors = 0
    with source.open(encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            expected, error = parse(line)
            actual = by_line.pop(i, None)
            if actual is None or actual["parse_error"] != error:
                raise ValueError(f"Line identity or error mismatch at {i}")
            if error:
                errors += 1
                continue
            if any(actual[k] != v for k, v in expected.items()):
                raise ValueError(f"Flattened fields differ at {i}")
            ids[actual["event_id"]] += 1
    if by_line:
        raise ValueError("Unexpected output records")
    return dict(
        records=len(rows),
        parse_errors=errors,
        distinct_ids=len(ids),
        duplicate_rows=sum(ids.values()) - len(ids),
    )


def verify(engine):
    target = ROOT / "work" / "wp5" / engine
    target.mkdir(exist_ok=True, parents=True)
    source = ROOT / "oracle/raw/source/customer_activity.jsonl"
    parquet = target / "events.parquet"
    evidence = target / "verified.json"
    evidence.unlink(missing_ok=True)
    log("transforming", engine=engine, source=source.name)
    flatten(source, parquet, engine)
    metrics = compare(source, parquet)
    if metrics["records"] != 20000 or metrics["distinct_ids"] != 20000:
        raise ValueError("Unexpected October event coverage")
    result = dict(
        engine=engine,
        source=source.name,
        sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        **metrics,
    )
    if engine == "spark":
        import pyspark

        result["spark_version"] = pyspark.__version__
    evidence.write_text(json.dumps(result, indent=2) + "\n")
    log("verified", **result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=["spark", "arrow"], default="spark")
    verify(parser.parse_args().engine)
