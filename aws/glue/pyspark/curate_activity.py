"""Glue 5 / Spark 3.5 job for content-addressed RETAILX activity JSONL."""
import json
import sys

from awsglue.context import GlueContext
from awsglue.job import Job
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext


def transform(spark, input_path, batch):
    from pyspark.sql import functions as F, types as T, Window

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
    raw = (spark.read.option("recursiveFileLookup", "true").text(input_path)
           .withColumn("source_uri", F.input_file_name())
           .withColumn("file_id", F.regexp_extract("source_uri", r"file_id=([0-9a-f]{64})/", 1))
           .withColumn("raw_line", F.col("value"))
           .withColumn("row_hash", F.sha2("raw_line", 256))
           .withColumn("obj", F.from_json("raw_line", schema, {"mode": "PERMISSIVE"})))
    flat = raw.select(
        F.lit(batch).alias("batch_id"), "file_id", "source_uri", "row_hash", "raw_line",
        F.col("obj.event_id").alias("event_id"), F.col("obj.event_ts").alias("event_ts_text"),
        F.col("obj.customer_id").alias("customer_id"), F.col("obj.event_type").alias("event_type"),
        F.col("obj.device.type").alias("device_type"), F.col("obj.device.os").alias("device_os"),
        F.col("obj.context.campaign").alias("campaign"), F.col("obj.context.source").alias("context_source"),
        F.col("obj._corrupt_record").alias("corrupt"), F.col("obj").isNull().alias("null_obj"))
    flat = flat.withColumn("event_ts", F.expr("try_to_timestamp(event_ts_text, 'yyyy-MM-dd HH:mm:ss')"))
    flat = flat.withColumn("reason_code",
        F.when(F.col("file_id") == "", "FILE_ID_REQUIRED")
         .when(F.col("null_obj") | F.col("corrupt").isNotNull(), "INVALID_JSON")
         .when(F.col("event_id").isNull() | (F.trim("event_id") == ""), "REQUIRED_EVENT_ID")
         .when(F.col("event_ts").isNull(), "INVALID_DATE")
         .when(~F.coalesce(F.col("event_type").isin("view", "search", "add_to_cart", "checkout"),
                           F.lit(False)), "INVALID_EVENT_TYPE"))
    invalid = flat.filter(F.col("reason_code").isNotNull())
    valid = flat.filter(F.col("reason_code").isNull())
    groups = valid.groupBy("event_id").agg(F.countDistinct("row_hash").alias("variants"))
    order = Window.partitionBy("event_id").orderBy("file_id", "row_hash")
    ranked = valid.join(groups, "event_id").withColumn("position", F.row_number().over(order))
    accepted = ranked.filter((F.col("variants") == 1) & (F.col("position") == 1))
    quarantine = ranked.filter((F.col("variants") > 1) | (F.col("position") > 1)).withColumn(
        "reason_code", F.when(F.col("variants") > 1, "CONFLICTING_KEY").otherwise("DUPLICATE_COPY"))
    return accepted, invalid, quarantine


def main():
    # Standard AWS Glue job initialization.
    args = getResolvedOptions(sys.argv, ["JOB_NAME", "INPUT_PATH", "OUTPUT_PATH", "BATCH_ID"])
    if not args["BATCH_ID"].replace("_", "").isalnum():
        raise ValueError("Invalid batch ID")
    sc = SparkContext.getOrCreate()
    glue_context = GlueContext(sc)
    spark = glue_context.spark_session
    job = Job(glue_context)
    job.init(args["JOB_NAME"], args)
    spark.conf.set("spark.sql.session.timeZone", "Asia/Kolkata")
    accepted, rejected, quarantine = transform(spark, args["INPUT_PATH"], args["BATCH_ID"])
    # Cache the common input once for the three outputs and count reconciliation.
    frames = [accepted.persist(), rejected.persist(), quarantine.persist()]
    try:
        counts = [frame.count() for frame in frames]
        source_count = spark.read.option("recursiveFileLookup", "true").text(args["INPUT_PATH"]).count()
        if source_count != sum(counts):
            raise RuntimeError("Activity reconciliation mismatch")
        for frame, name in zip(frames, ("accepted", "rejected", "quarantine")):
            frame.write.mode("errorifexists").parquet(args["OUTPUT_PATH"].rstrip("/") + "/" + name + "/")
        print(json.dumps({"event": "activity_curated", "batch_id": args["BATCH_ID"],
                          "source": source_count, "accepted": counts[0],
                          "rejected": counts[1], "quarantined": counts[2]}))
        job.commit()
    finally:
        for frame in frames:
            frame.unpersist()


if __name__ == "__main__":
    main()
