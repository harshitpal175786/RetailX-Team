"""Cross-check the submitted WP1 inventory independently of database runs."""

import csv
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs/wp1"


def rows(name):
    with (DOCS / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Investigation(unittest.TestCase):
    def test_inventory_matches_sources(self):
        files = rows("inventory.csv")
        self.assertEqual(len(files), 38)
        self.assertEqual(sum(int(r["data_rows"]) for r in files), 384160)
        reference = json.loads((ROOT / "shared/source_files.json").read_text())
        self.assertEqual(set(reference), {r["filename"] for r in files})
        for entry in files:
            path = ROOT / "oracle/raw/source" / entry["filename"]
            self.assertEqual(entry["sha256"], reference[path.name]["sha256"])
            self.assertEqual(
                hashlib.sha256(path.read_bytes()).hexdigest(), entry["sha256"]
            )
            self.assertEqual(path.stat().st_size, int(entry["bytes"]))
            with path.open(encoding="utf-8", newline="") as stream:
                reader = csv.reader(stream) if path.suffix == ".csv" else stream
                if path.suffix == ".csv":
                    self.assertEqual(next(reader), entry["fields"].split(";"))
                self.assertEqual(sum(1 for _ in reader), int(entry["data_rows"]))

    def test_all_fields_profiled_and_mapped(self):
        files = {r["filename"]: r for r in rows("inventory.csv")}
        columns = rows("columns.csv")
        lineage = (DOCS / "lineage.md").read_text(encoding="utf-8")
        self.assertEqual(len(columns), 415)
        self.assertEqual(
            {(r["filename"], r["field"]) for r in columns},
            {(name, k) for name, r in files.items() for k in r["fields"].split(";")},
        )
        for row in columns:
            self.assertIn(row["field"], lineage)
            self.assertTrue(row["inferred_type"])
            self.assertAlmostEqual(
                float(row["null_rate"]),
                int(row["null_count"]) / int(files[row["filename"]]["data_rows"]),
                delta=0.00000051,
            )
        self.assertEqual(
            sum(int(r["null_count"]) for r in columns if r["field"] == "customer_id"),
            250,
        )
        self.assertEqual(
            sum(int(r["invalid_temporal_values"] or 0) for r in columns), 150
        )
