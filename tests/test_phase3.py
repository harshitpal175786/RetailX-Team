"""Integration tests over synthetic inputs. No AWS credentials or Oracle server needed."""

import csv
from contextlib import closing, redirect_stdout
import io
import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
for name in ["python/runner", "aws/lambda", "aws/s3"]:
    sys.path.append(str(ROOT / name))
import run
from handler import verify
from upload_raw import upload


class PhaseThree(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.src = self.work / "input"
        shutil.copytree(ROOT / "tests/sample", self.src)
        self.sales = self.src / "sales_2026-10-15.csv"

    def execute(self, batch="sample_v1"):
        with redirect_stdout(io.StringIO()):
            return run.run(self.src, self.work, batch)

    def rows(self, query):
        with closing(sqlite3.connect(self.work / "offline.db")) as db:
            return db.execute(query).fetchall()

    def test_pilot_and_renamed_replay(self):
        result = self.execute()
        self.assertEqual((result["sales"], result["net_amount"]), (2, "280.00"))
        self.assertEqual(
            self.rows(
                "SELECT customer_key,category,net_amount FROM fact_sales JOIN dim_product USING(product_key) ORDER BY sold_at"
            ),
            [("C999999", "Sports", 180), ("0", "Electronics", 100)],
        )
        self.assertEqual(
            self.rows("SELECT SUM(quantity_delta) FROM fact_inventory"), [(7,)]
        )
        self.assertEqual(
            self.rows("SELECT device_os,context_source FROM fact_activity"),
            [("Android", "test-app")],
        )
        self.assertEqual(len(list((self.work / "sample_v1").glob("report_*.csv"))), 10)
        self.assertEqual(self.execute()["added"], 0)
        self.sales.rename(self.src / "sales_renamed.csv")
        self.assertEqual(self.execute("replay")["added"], 0)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM fact_sales"), [(2,)])

    def test_validation(self):
        with self.sales.open() as f:
            reader = csv.DictReader(f)
            template = next(reader)
        cases = [
            ("quantity", "-1", "BAD_QUANTITY"),
            ("quantity", "1.5", "BAD_QUANTITY"),
            ("unit_price", "-1", "BAD_PRICE"),
            ("discount_pct", "1.2", "BAD_DISCOUNT"),
            ("product_id", "MISSING", "UNKNOWN_PRODUCT"),
            ("store_id", "MISSING", "UNKNOWN_STORE"),
            ("payment_method", "Other", "BAD_PAYMENT"),
            ("channel", "Unknown", "BAD_CHANNEL"),
            ("net_amount", "0", "BAD_NET"),
            ("gross_amount", "abc", "BAD_GROSS"),
            ("transaction_ts", "2026-02-30 10:00:00", "BAD_DATE"),
        ]
        with self.sales.open("a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(template))
            for i, (field, value, _) in enumerate(cases):
                writer.writerow(
                    {**template, field: value, "transaction_id": f"CASE{i}"}
                )
            writer.writerow(
                {
                    **template,
                    "transaction_id": "FREE",
                    "net_amount": "0",
                    "discount_pct": "1",
                }
            )
        self.execute()
        reasons = dict(
            self.rows("SELECT business_id,reason FROM rx_outcome WHERE dataset='sales'")
        )
        for i, (_, _, reason) in enumerate(cases):
            with self.subTest(rule=reason):
                self.assertEqual(reasons[f"CASE{i}"], reason)
        self.assertIsNone(reasons["FREE"])

    def test_conflict_and_bad_json(self):
        with self.sales.open() as f:
            lines = f.readlines()
        lines[2] = lines[2].replace("Card", "UPI")
        self.sales.write_text("".join(lines))
        with (self.src / "customer_activity.jsonl").open("a") as f:
            f.write("broken\n")
        self.execute()
        self.assertEqual(
            self.rows("SELECT COUNT(*) FROM rx_rejects WHERE reason='KEY_CONFLICT'"),
            [(2,)],
        )
        self.assertEqual(
            self.rows("SELECT payload FROM rx_rejects WHERE reason='BAD_JSON'"),
            [("broken\n",)],
        )

    def test_drift_does_not_change_prior_commit(self):
        self.execute()
        self.src = self.work / "incident"
        self.src.mkdir()
        changed = self.src / self.sales.name
        changed.write_text(
            self.sales.read_text().replace("net_amount", "net_amount,extra")
        )
        with self.assertRaises(ValueError):
            self.execute()
        self.execute("incident")
        self.assertEqual(
            self.rows("SELECT COUNT(*) FROM rx_rejects WHERE reason='SCHEMA_DRIFT'"),
            [(3,)],
        )
        self.assertEqual(self.rows("SELECT SUM(net_amount) FROM fact_sales"), [(280,)])

    def test_failure_rollback_and_retry(self):
        with patch.object(
            run, "reconcile", side_effect=ValueError("failed net comparison")
        ):
            with self.assertRaises(ValueError):
                self.execute()
        self.assertEqual(self.rows("SELECT COUNT(*) FROM fact_sales"), [(0,)])
        self.assertEqual(self.execute()["net_amount"], "280.00")

    def test_cloud_contract(self):
        client = Mock()
        upload(self.src, "pilot", "test", client)
        self.assertEqual(client.put_object.call_count, 10)
        self.assertEqual(
            client.put_object.call_args.kwargs["Key"], "manifests/raw/pilot.json"
        )
        rows = [{}, {"Data": [{"VarCharValue": "2"}, {"VarCharValue": "280.00"}]}]
        expected = dict(batch_id="pilot", expected_count=2, expected_net="280.00")
        self.assertTrue(verify(expected, rows)["verified"])
        with self.assertRaises(ValueError):
            verify({**expected, "expected_count": 3}, rows)
        for file in ["aws/iam/release-role.json", "aws/step_functions/workflow.json"]:
            json.loads((ROOT / file).read_text())
