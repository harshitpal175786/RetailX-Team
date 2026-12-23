"""SQLite rule tests, report cross-checks and explicit optional Spark parity."""

import os
import csv
import json
import sys
import io
import tempfile
import unittest
from pathlib import Path
from contextlib import closing, redirect_stdout

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "python/runner"))
import run
from wp4 import run_reports
from wp5 import compare, flatten


class ValidationRules(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        work = Path(directory.name)
        with redirect_stdout(io.StringIO()):
            run.run(ROOT / "tests/sample", work, "test", wp2=True)
        self.db = run.connect(False, work)
        self.addCleanup(self.db.close)
        self.db.execute("DELETE FROM rx_outcome WHERE dataset='sales'")
        self.db.execute(
            "DELETE FROM rx_stage WHERE dataset='sales' AND business_id<>'T99999993'"
        )

    def reason(self, change):
        self.db.execute("UPDATE rx_stage SET " + change + " WHERE dataset='sales'")
        self.db.execute(
            run.sql("validation/classify.sql"), dict(batch="test", kind="sales")
        )
        return self.db.execute(
            "SELECT reason FROM rx_outcome WHERE dataset='sales'"
        ).fetchone()[0]

    def test_missing_date(self):
        self.assertEqual(self.reason("occurred_at=NULL"), "BAD_DATE")

    def test_fractional_units(self):
        self.assertEqual(self.reason("qty=1.5"), "BAD_QUANTITY")

    def test_missing_store(self):
        self.assertEqual(self.reason("store_id='BAD'"), "UNKNOWN_STORE")

    def test_unknown_payment(self):
        self.assertEqual(self.reason("payment='Other'"), "BAD_PAYMENT")

    def test_high_discount(self):
        self.assertEqual(self.reason("discount_rate=1.01"), "BAD_DISCOUNT")

    def test_half_cent_boundary(self):
        self.assertIsNone(self.reason("discount_rate=0.00005"))

    def test_over_half_cent(self):
        self.assertEqual(self.reason("discount_rate=0.00006"), "BAD_NET")


class ReportsAndEvents(unittest.TestCase):
    def test_tied_second_rank_and_replay(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            work = Path(folder)
            run.run(ROOT / "tests/sample", work, "sample")
            self.assertEqual(run.run(ROOT / "tests/sample", work, "sample")["added"], 0)
            with closing(run.connect(False, work)) as db:
                for key in ["PRODA", "PRODB"]:
                    db.execute(
                        """INSERT INTO dim_product SELECT ?,?,product_name,category,list_price,supplier_id,valid_from,valid_to FROM dim_product WHERE product_key='P09999@base'""",
                        (key, key),
                    )
                    db.execute(
                        """INSERT INTO fact_sales SELECT ?,batch_id,file_id,row_no,sold_at,date_key,customer_key,store_id,?,qty,unit_price,discount_rate,gross_amount,net_amount,channel,payment FROM fact_sales WHERE transaction_id='T99999991'""",
                        (key, key),
                    )
                run_reports(db, work / "reports")
            with (work / "reports/report_10.csv").open() as stream:
                self.assertEqual(
                    {row["product_id"] for row in csv.DictReader(stream)},
                    {"PRODA", "PRODB"},
                )
            self.assertTrue(
                json.loads((work / "reports/plans.json").read_text())["same_rows"]
            )

    def exercise(self, engine):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "events.jsonl"
            row = (ROOT / "tests/sample/customer_activity.jsonl").read_text().strip()
            p.write_text(row + "\n{bad json\n" + row + "\n")
            output = p.with_suffix(".parquet")
            flatten(p, output, engine)
            self.assertEqual(
                compare(p, output),
                dict(records=3, parse_errors=1, distinct_ids=1, duplicate_rows=1),
            )

    def test_arrow_bad_json_and_repeat(self):
        self.exercise("arrow")

    @unittest.skipUnless(
        os.environ.get("RETAILX_SPARK_TEST") == "1",
        "Requires a Spark runtime with loopback sockets",
    )
    def test_spark_bad_json_and_repeat(self):
        self.exercise("spark")
