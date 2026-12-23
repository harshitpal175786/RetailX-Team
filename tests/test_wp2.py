"""Exercise WP2 without needing warehouse objects or cloud access."""

from contextlib import redirect_stdout
import io
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "python/runner"))
from run import run
from wp2_balance import audit


class LandingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        with redirect_stdout(io.StringIO()):
            self.result = run(ROOT / "tests/sample", self.folder, "pilot", wp2=True)
        self.db = sqlite3.connect(self.folder / "offline.db")
        self.addCleanup(self.db.close)

    def test_landing_immutable(self):
        for table in ("rx_raw", "rx_files"):
            for stmt in [
                f"UPDATE {table} SET batch_id='other'",
                f"DELETE FROM {table}",
            ]:
                with self.assertRaisesRegex(sqlite3.IntegrityError, "append-only"):
                    self.db.execute(stmt)
        self.assertEqual(
            self.db.execute(
                "SELECT COUNT(*) FROM rx_landing WHERE filename IS NOT NULL AND ingested_at IS NOT NULL AND batch_id='pilot'"
            ).fetchone()[0],
            12,
        )

    def test_payload_and_replay(self):
        self.assertEqual(
            [
                self.result[k]
                for k in (
                    "source",
                    "raw",
                    "staged",
                    "accepted",
                    "rejected",
                    "quarantined",
                )
            ],
            [12, 12, 12, 10, 1, 1],
        )
        self.assertEqual(
            self.db.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE name LIKE 'fact_%'"
            ).fetchone()[0],
            0,
        )
        rows = self.db.execute(
            "SELECT filename,row_no,reason,payload FROM rx_rejects JOIN rx_files USING(dataset,file_id,batch_id)"
        ).fetchall()
        self.assertEqual({r[2] for r in rows}, {"DUPLICATE", "BAD_QUANTITY"})
        for name, num, _, payload in rows:
            self.assertEqual(
                payload,
                (ROOT / "tests/sample" / name)
                .read_text()
                .splitlines(keepends=True)[num],
            )
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                run(ROOT / "tests/sample", self.folder, "pilot", wp2=True)["added"], 0
            )

    def test_missing_outcome_fails(self):
        self.db.execute("DELETE FROM rx_outcome WHERE reason='BAD_QUANTITY'")
        with self.assertRaisesRegex(ValueError, "Unbalanced file"):
            audit(self.db.cursor(), "pilot", self.folder)
        self.db.rollback()
