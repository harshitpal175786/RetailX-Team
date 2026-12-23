"""Check the shared starter with the Python standard library on each laptop."""
import csv
from decimal import Decimal
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "tests" / "sample"


def read_rows(pattern):
    for path in sorted(SAMPLE.glob(pattern)):
        with path.open(encoding="utf-8", newline="") as source:
            yield from csv.DictReader(source)


class StarterTests(unittest.TestCase):
    def test_sample_sales(self):
        rows = list(read_rows("sales_*.csv"))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0], rows[1])
        self.assertEqual(rows[2]["quantity"], "0")
        self.assertEqual(rows[3]["customer_id"], "")
        self.assertEqual(sum(Decimal(rows[i]["net_amount"]) for i in (0, 3)), Decimal("280.00"))

    def test_product_update_and_inventory(self):
        product, = read_rows("products.csv")
        changed, = read_rows("products_update_*.csv")
        self.assertEqual(product["product_id"], changed["product_id"])
        self.assertEqual(changed["effective_from"], "2026-10-16")
        self.assertNotEqual(product["category"], changed["category"])
        movements = read_rows("inventory_movements.csv")
        self.assertEqual(sum(int(row["quantity_delta"]) for row in movements), 7)

    def test_event(self):
        event = json.loads((SAMPLE / "customer_activity.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(event["device"]["os"], "Android")
        self.assertEqual(event["context"]["source"], "test-app")

    def test_documentation_links(self):
        for doc in [ROOT / "README.md", *ROOT.glob("*/**/README.md"), ROOT / "docs/phases.md"]:
            if any(part.startswith(".") for part in doc.relative_to(ROOT).parts):
                continue
            for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
                if "://" not in link and not link.startswith("#"):
                    target = doc.parent / link.split("#")[0]
                    self.assertTrue(target.exists(), f"{doc.name} references missing {link}")
