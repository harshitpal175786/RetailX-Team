import hashlib
import unittest
from pathlib import Path

from python.ingestion.load_raw import entity_for, parse_records

SAMPLE = Path(__file__).resolve().parent / "sample"


class WP2ParserTests(unittest.TestCase):
    def test_sample_files_match_schema(self):
        files = sorted(p for p in SAMPLE.iterdir() if p.suffix in (".csv", ".jsonl"))
        self.assertEqual(len(files), 9)
        total = 0
        for path in files:
            error, rows = parse_records(entity_for(path.name), path.read_bytes())
            self.assertIsNone(error, path.name)
            self.assertTrue(all(row[2] is not None and row[3] is None for row in rows), path.name)
            self.assertEqual([r[0] for r in rows], list(range(1, len(rows) + 1)))
            total += len(rows)
        self.assertEqual(total, 12)

    def test_sales_duplicates_and_blank_customer_preserved(self):
        path = SAMPLE / "sales_2026-10-15.csv"
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        _, rows = parse_records("sales", path.read_bytes())
        self.assertEqual(rows[0][2], rows[1][2])
        self.assertEqual(rows[2][2]["quantity"], "0")
        self.assertEqual(before, hashlib.sha256(path.read_bytes()).hexdigest())
        _, later = parse_records("sales", (SAMPLE / "sales_2026-10-16.csv").read_bytes())
        self.assertEqual(later[0][2]["customer_id"], "")

    def test_drift_and_bad_json(self):
        error, rows = parse_records("sales", b"transaction_id,unexpected\nT1,x\n")
        self.assertIsNotNone(error)
        self.assertEqual(rows[0][1], "T1,x\n")
        error, rows = parse_records("customer_activity", b'{"event_id":\n')
        self.assertIsNone(error)
        self.assertIsNotNone(rows[0][3])
        self.assertEqual(rows[0][1], '{"event_id":\n')


if __name__ == "__main__":
    unittest.main()
