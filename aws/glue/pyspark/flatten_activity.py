"""Flatten JSONL to the shared M3 -> M2 interface. Run with spark-submit."""
import argparse


def flatten(spark, input_path, batch_id):
    from pyspark.sql import functions as F, types as T

    schema = T.StructType([
        T.StructField("event_id", T.StringType()),
        T.StructField("event_ts", T.StringType()),
        T.StructField("customer_id", T.StringType()),
        T.StructField("event_type", T.StringType()),
        T.StructField("device", T.StructType([
            T.StructField("type", T.StringType()), T.StructField("os", T.StringType())])),
        T.StructField("context", T.StructType([
            T.StructField("campaign", T.StringType()), T.StructField("source", T.StringType())])),
        T.StructField("_corrupt_record", T.StringType()),
    ])
    # File bytes define identity; position within each file defines row number.
    files = spark.read.format("binaryFile").option("recursiveFileLookup", "true").load(input_path)
    files = files.filter(F.col("path").endswith(".jsonl")).select(
        F.sha2("content", 256).alias("file_id"),
        F.regexp_replace(F.decode("content", "UTF-8"), "^\ufeff", "").alias("text"))
    # Remove one terminating newline before exploding. Never carry the full
    # file text into each output row or split it again after the explode.
    content = F.regexp_replace("text", "\\r?\\n$", "")
    lines = files.filter(F.length("text") > 0).select(
        "file_id", F.posexplode(F.split(content, "\\r?\\n", -1)).alias("pos", "raw_line"))
    parsed = lines.withColumn("obj", F.from_json("raw_line", schema, {"mode": "PERMISSIVE"}))
    return parsed.select(
        F.lit(batch_id).alias("batch_id"), "file_id", (F.col("pos") + 1).cast("long").alias("row_no"),
        F.col("obj.event_id").alias("event_id"), F.col("obj.event_ts").alias("event_ts"),
        F.col("obj.customer_id").alias("customer_id"), F.col("obj.event_type").alias("event_type"),
        F.col("obj.device.type").alias("device_type"), F.col("obj.device.os").alias("device_os"),
        F.col("obj.context.campaign").alias("campaign"), F.col("obj.context.source").alias("context_source"),
        "raw_line",
        F.when(F.col("obj").isNull() | F.col("obj._corrupt_record").isNotNull(),
               F.lit("INVALID_JSON")).otherwise(F.lit(None).cast("string")).alias("parse_error"))


def main():
    from pyspark.sql import SparkSession

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="JSONL file or directory")
    parser.add_argument("--output", required=True, help="Private output directory")
    parser.add_argument("--batch", required=True)
    args = parser.parse_args()
    spark = SparkSession.builder.appName("retailx-activity-flatten").getOrCreate()
    try:
        frame = flatten(spark, args.input, args.batch)
        # Existing outputs are never overwritten. Use a fresh output path for a new run.
        frame.write.mode("errorifexists").parquet(args.output)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
