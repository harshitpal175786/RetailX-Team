"""Local Spark job. The Arrow engine provides an offline fixture and parity check."""

import argparse
import json
import tempfile
from pathlib import Path

FIELDS = [
    "event_id",
    "event_ts",
    "customer_id",
    "event_type",
    "device_type",
    "device_os",
    "campaign",
    "context_source",
]


def parse(line):
    try:
        obj = json.loads(line)
        fields = [obj.get(k) for k in FIELDS[:4]]
        fields += [obj["device"].get(k) for k in ("type", "os")]
        fields += [obj["context"].get(k) for k in ("campaign", "source")]
        if any(v is not None and not isinstance(v, str) for v in fields):
            raise ValueError
        return dict(zip(FIELDS, fields)), None
    except (ValueError, KeyError, TypeError, AttributeError):
        return dict.fromkeys(FIELDS), "BAD_JSON"


def flatten(source, output, engine="spark"):
    import pyarrow as pa
    import pyarrow.parquet as pq

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if engine == "arrow":
        with open(source, encoding="utf-8") as f:
            records = []
            for i, line in enumerate(f, 1):
                data, error = parse(line)
                records.append(dict(row_no=i, **data, parse_error=error))
        schema = pa.schema(
            [("row_no", pa.int64())]
            + [(k, pa.string()) for k in FIELDS + ["parse_error"]]
        )
        pq.write_table(pa.Table.from_pylist(records, schema=schema), output)
        return

    from pyspark.sql import SparkSession, functions as F

    spark = SparkSession.builder.appName("RetailX-events").getOrCreate()
    try:
        # Index lines before parsing. Neither malformed lines nor repeated IDs disappear.
        indexed = spark.sparkContext.textFile(
            Path(source).resolve().as_uri()
        ).zipWithIndex()
        data = spark.createDataFrame(
            indexed.map(lambda x: (x[1] + 1, x[0])), "row_no long, line string"
        )
        schema = (
            "event_id string, event_ts string, customer_id string, event_type string,"
            "device struct<type:string,os:string>,context struct<campaign:string,source:string>,"
            "_corrupt_record string"
        )
        parsed = data.withColumn("e", F.from_json("line", schema))
        bad = F.expr(
            "e IS NULL OR e._corrupt_record IS NOT NULL OR e.device IS NULL OR e.context IS NULL"
        )
        result = parsed.select(
            "row_no",
            *["e." + k for k in FIELDS[:4]],
            F.col("e.device.type").alias("device_type"),
            F.col("e.device.os").alias("device_os"),
            F.col("e.context.campaign").alias("campaign"),
            F.col("e.context.source").alias("context_source"),
            F.when(bad, "BAD_JSON").alias("parse_error"),
        )
        with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
            path = Path(tmp).resolve() / "events"
            result.coalesce(1).write.parquet(path.as_uri())
            next(path.glob("part-*.parquet")).replace(output)
    finally:
        spark.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("output")
    parser.add_argument("--engine", choices=["spark", "arrow"], default="spark")
    flatten(**vars(parser.parse_args()))
