# WP5 | Python and PySpark

- [Runner](../../python/runner/run.py) accepts the input path, batch, work directory, event engine and database flags. Standard output contains structured JSON for profiling, landing, commit, failure and replay. Landing records include file ID and row count. Only a commit confirms success.
- [Pandas](../../python/profiling/profile_inputs.py) profiles input columns. [SQL](../../oracle/validation/classify.sql) applies business validation. The registry identifies a file by dataset and checksum. The runner rejects a changed delivery under an existing batch ID and rejects a mixture of new files and prior inputs. A renamed sales copy under a new batch ID produces zero additional facts.
- [Spark transformation](../../aws/glue/pyspark/flatten_events.py) numbers raw JSONL lines, parses nested structures, flattens device and context and writes Parquet with a parse error field. Business duplicates remain visible to downstream SQL.
- [Parity check](../../python/runner/wp5.py) reads back Parquet and verifies line identity, all eight values, parse errors and event IDs. The [Arrow run](arrow.json) verified 20,000 lines and 20,000 unique IDs. The native attempt stopped at JVM gateway startup because loopback socket creation was denied. Only the Spark mode can write native evidence.
- [Tests](../../tests/test_wp4_wp5.py) isolate the SQL rules for invalid dates, fractional units, missing stores, unsupported payment, out-of-range discounts and half-cent boundaries. Other checks cover a malformed event, a repeated ID, ties, schema drift and rollback. [Test log](tests.txt) records 24 passes and one skipped native integration test.

## Run on a Spark-capable computer

Install requirements-local.txt and PySpark with a compatible Java runtime. Run the following from the repository root with the environment activated. On the project Mac, [Run-WP5-Spark.command](../../Run-WP5-Spark.command) also checks the existing pyspark1 environment for a matching Python version.

```sh
python3 python/runner/wp5.py --engine spark
RETAILX_SPARK_TEST=1 python3 -m unittest discover -s tests -v
```

Check work/wp5/spark/verified.json for the Spark version and row counts. To run the complete pilot with Spark, use a new directory so the registry cannot skip a prior Arrow batch.

```sh
python3 python/runner/run.py --folder tests/sample --batch spark_pilot --work work/spark-pilot --events spark
python3 python/runner/run.py --folder tests/sample --batch spark_pilot --work work/spark-pilot --events spark
```

Expect two sales, one activity fact, two movements, 280.00 net and no additional facts on replay. No AWS account is required.
