"""AWS Glue 5 sales job. Input CSVs must have one record per physical line."""
import csv
from decimal import Decimal
import json
import re
import sys

from awsglue.context import GlueContext
from awsglue.job import Job
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from pyspark.sql import functions as F, Window

COLS = ("transaction_id transaction_ts store_id customer_id product_id quantity "
        "unit_price discount_pct payment_method channel gross_amount net_amount").split()


def csv_error(line):
    """Flag malformed rows and unexpected column counts before Spark parses them."""
    try:
        fields = next(csv.reader([line], strict=True))
        return None if len(fields) == len(COLS) else "CSV_COLUMN_COUNT"
    except (csv.Error, StopIteration):
        return "MALFORMED_CSV"


def read_sales(sc, spark, root):
    """Read each single-line CSV with stable file hash and 1-based record number."""
    jvm = sc._jvm
    conf = sc._jsc.hadoopConfiguration()
    path = jvm.org.apache.hadoop.fs.Path(root)
    fs = path.getFileSystem(conf)
    files = fs.listFiles(path, True)
    parts = []
    while files.hasNext():
        item = files.next().getPath()
        uri = item.toString()
        if not uri.lower().endswith(".csv"):
            continue
        stream = fs.open(item)
        reader = jvm.java.io.BufferedReader(jvm.java.io.InputStreamReader(stream, "UTF-8"))
        try:
            header = reader.readLine()
        finally:
            reader.close()
        names = next(csv.reader([header or ""]), [])
        names = [n.lstrip("\ufeff").strip().lower() for n in names]
        if names != COLS:
            raise ValueError("SCHEMA_DRIFT: " + uri)
        # Hash the unchanged bytes using a streaming Java digest.
        digest = jvm.java.security.MessageDigest.getInstance("SHA-256")
        stream = jvm.java.security.DigestInputStream(fs.open(item), digest)
        try:
            stream.transferTo(jvm.java.io.OutputStream.nullOutputStream())
        finally:
            stream.close()
        file_id = bytes(digest.digest()).hex()
        # zipWithIndex is per file; index 0 is the header.
        lines = sc.textFile(uri).zipWithIndex().filter(lambda x: x[1] > 0)
        parts.append(lines.map(lambda x, f=file_id, u=uri: (f, u, x[1], x[0])))
    if not parts:
        raise ValueError("No sales CSV files")
    schema = "file_id string, source_uri string, source_row_no long, raw_line string, csv_error string"
    rows = sc.union(parts).map(lambda row: (*row, csv_error(row[3])))
    return spark.createDataFrame(rows, schema)


def master_ids(spark, path, column):
    return (spark.read.option("header", "true").option("recursiveFileLookup", "true")
            .csv(path).select(F.trim(F.col(column)).alias(column)).distinct()
            .withColumn("known_" + column, F.lit(True)))


def classify(spark, source, args):
    schema = ",".join(c + " STRING" for c in COLS)
    df = source.withColumn("parsed", F.from_csv("raw_line", schema, {
        "sep": ",", "quote": '"', "escape": '"', "mode": "PERMISSIVE"
    }))
    df = df.withColumn("source_filename", F.regexp_extract("source_uri", r"([^/]+)$", 1))
    df = df.select("*", *[F.trim(F.col("parsed." + c)).alias(c) for c in COLS]).drop("parsed")
    for c in COLS:
        df = df.withColumn(c, F.when(F.col(c) == "", None).otherwise(F.col(c)))
    df = df.withColumn("row_hash", F.sha2(F.to_json(F.struct(*[F.col(c) for c in COLS])), 256))
    df = (df.withColumn("ts", F.expr("try_to_timestamp(transaction_ts, 'yyyy-MM-dd HH:mm:ss')"))
          .withColumn("qty", F.expr("try_cast(quantity as bigint)"))
          .withColumn("price", F.expr("try_cast(unit_price as decimal(18,2))"))
          .withColumn("discount", F.expr("try_cast(discount_pct as decimal(8,4))"))
          .withColumn("gross", F.expr("try_cast(gross_amount as decimal(18,2))"))
          .withColumn("net", F.expr("try_cast(net_amount as decimal(18,2))")))
    for col, path in (("store_id", args["STORE_PATH"]), ("product_id", args["PRODUCT_PATH"]),
                      ("customer_id", args["CUSTOMER_PATH"])):
        df = df.join(master_ids(spark, path, col), col, "left")
    payment = F.lower("payment_method")
    channel = F.lower("channel")
    reason = (F.when(F.col("csv_error").isNotNull(), F.col("csv_error"))
              .when(F.col("transaction_id").isNull(), "MISSING_TRANSACTION_ID")
              .when(F.col("ts").isNull(), "INVALID_DATE")
              .when(F.col("known_store_id").isNull(), "UNKNOWN_STORE")
              .when(F.col("known_product_id").isNull(), "UNKNOWN_PRODUCT")
              .when(F.col("customer_id").isNotNull() & F.col("known_customer_id").isNull(), "UNKNOWN_CUSTOMER")
              .when(~F.coalesce(F.col("quantity").rlike(r"^[0-9]+$"), F.lit(False)) |
                    F.col("qty").isNull() | (F.col("qty") <= 0), "INVALID_QUANTITY")
              .when(~F.coalesce(F.col("unit_price").rlike(r"^[0-9]+(\.[0-9]{1,2})?$"), F.lit(False)) |
                    F.col("price").isNull() | (F.col("price") <= 0), "INVALID_PRICE")
              .when(~F.coalesce(F.col("discount_pct").rlike(r"^[0-9]+(\.[0-9]{1,4})?$"), F.lit(False)) |
                    F.col("discount").isNull() | (F.col("discount") > 1), "INVALID_DISCOUNT")
              .when(~F.coalesce(F.col("gross_amount").rlike(r"^[0-9]+(\.[0-9]{1,2})?$"), F.lit(False)) |
                    ~F.coalesce(F.col("net_amount").rlike(r"^[0-9]+(\.[0-9]{1,2})?$"), F.lit(False)) |
                    F.col("gross").isNull() | F.col("net").isNull(), "INVALID_AMOUNT")
              .when((F.abs(F.col("gross") - F.round(F.col("qty") * F.col("price"), 2)) > F.lit(Decimal("0.01"))) |
                    (F.abs(F.col("net") - F.round(F.col("gross") * (1 - F.col("discount")), 2)) > F.lit(Decimal("0.01"))),
                    "AMOUNT_MISMATCH")
              .when(~F.coalesce(payment.isin("upi", "netbanking", "cash", "card"), F.lit(False)), "INVALID_PAYMENT")
              .when(~F.coalesce(channel.isin("store", "mobile", "web"), F.lit(False)), "INVALID_CHANNEL"))
    df = df.withColumn("reason_code", reason)
    rejected = df.filter(F.col("reason_code").isNotNull())
    valid = df.filter(F.col("reason_code").isNull())
    variants = valid.groupBy("transaction_id").agg(F.countDistinct("row_hash").alias("variants"))
    order = Window.partitionBy("transaction_id").orderBy("source_uri", "file_id", "source_row_no")
    ranked = valid.join(variants, "transaction_id").withColumn("position", F.row_number().over(order))
    accepted = ranked.filter((F.col("variants") == 1) & (F.col("position") == 1))
    quarantine = ranked.filter((F.col("variants") > 1) | (F.col("position") > 1)).withColumn(
        "reason_code", F.when(F.col("variants") > 1, "CONFLICTING_KEY").otherwise("DUPLICATE_COPY"))
    return accepted, rejected, quarantine


def main():
    args = getResolvedOptions(sys.argv, ["JOB_NAME", "BATCH_ID", "SOURCE_PATH", "STORE_PATH",
                                         "PRODUCT_PATH", "CUSTOMER_PATH", "OUTPUT_PATH"])
    if not re.fullmatch(r"[A-Za-z0-9_]{1,100}", args["BATCH_ID"]):
        raise ValueError("Invalid batch ID")
    sc = SparkContext.getOrCreate()
    glue = GlueContext(sc)
    spark = glue.spark_session
    spark.conf.set("spark.sql.session.timeZone", "Asia/Kolkata")
    job = Job(glue)
    job.init(args["JOB_NAME"], args)
    source = read_sales(sc, spark, args["SOURCE_PATH"]).withColumn("batch_id", F.lit(args["BATCH_ID"])).persist()
    frames = []
    try:
        accepted, rejected, quarantine = classify(spark, source, args)
        frames = [accepted.persist(), rejected.persist(), quarantine.persist()]
        source_count = source.count()
        counts = [frame.count() for frame in frames]
        if source_count != sum(counts):
            raise RuntimeError("COUNT_RECONCILIATION_FAILED")
        for frame, label in zip(frames, ("accepted", "rejected", "quarantine")):
            frame.write.mode("errorifexists").parquet(args["OUTPUT_PATH"].rstrip("/") + "/" + label)
        report = {"batch_id": args["BATCH_ID"], "source_count": source_count,
                  "accepted_count": counts[0], "rejected_count": counts[1],
                  "quarantined_count": counts[2], "difference": source_count - sum(counts)}
        spark.createDataFrame([report]).write.mode("errorifexists").json(args["OUTPUT_PATH"].rstrip("/") + "/reconciliation")
        print(json.dumps({"event": "sales_reconciled", **report}))
        job.commit()
    finally:
        source.unpersist()
        for frame in frames:
            frame.unpersist()


if __name__ == "__main__":
    main()
