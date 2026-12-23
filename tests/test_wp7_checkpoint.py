import tempfile
import unittest
from pathlib import Path

from python.runner.batch_checkpoint import evaluate, inspect_file, quarantine_files


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.entry = {"entity": "sales", "filename": "sales_test.csv",
                      "file_id": "abc", "source_count": 3, "schema_error": None}
        self.base = {"batch_id": "closed", "files": [self.entry]}

    def test_duplicate_batch(self):
        result = evaluate(self.base, "closed", [self.entry])
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["quarantined_count"], 3)
        self.assertEqual(result["difference"], 0)

    def test_schema_drift(self):
        entry = {**self.entry, "schema_error": "SCHEMA_DRIFT"}
        self.assertEqual(evaluate(self.base, "new", [entry])["files"][0]["reason_code"], "SCHEMA_DRIFT")

    def test_changed_file(self):
        entry = {**self.entry, "file_id": "changed"}
        self.assertEqual(evaluate(self.base, "closed", [entry])["files"][0]["reason_code"], "FILE_CHANGED")

    def test_new_file_in_closed_batch(self):
        entry = {**self.entry, "filename": "sales_new.csv", "file_id": "new"}
        self.assertEqual(evaluate(self.base, "closed", [entry])["files"][0]["reason_code"], "CLOSED_BATCH")

    def test_new_batch_duplicate_content(self):
        result = evaluate(self.base, "new", [self.entry])
        self.assertEqual(result["files"][0]["reason_code"], "DUPLICATE_FILE")

    def test_new_data_pending_validation(self):
        entry = {**self.entry, "filename": "sales_new.csv", "file_id": "new"}
        result = evaluate(self.base, "new", [entry])
        self.assertEqual(result["pending_oracle_count"], 3)
        self.assertEqual(result["accepted_count"], 0)

    def test_quarantine_preserves_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "sales_test.csv"
            source.write_text("transaction_id,extra\nT1,x\n", encoding="utf-8")
            entry = inspect_file(source)
            self.assertEqual(entry["schema_error"], "SCHEMA_DRIFT")
            report = evaluate(self.base, "closed", [entry])
            quarantine_files(source, report["files"], Path(tmp) / "held")
            self.assertTrue(source.exists())
            self.assertEqual((Path(tmp) / "held" / entry["file_id"] / source.name).read_bytes(),
                             source.read_bytes())

    def test_unreadable_count_is_unknown(self):
        entry = {**self.entry, "source_count": None, "schema_error": "UNREADABLE_SOURCE"}
        result = evaluate(self.base, "new", [entry])
        self.assertIsNone(result["source_count"])
        self.assertIsNone(result["difference"])
