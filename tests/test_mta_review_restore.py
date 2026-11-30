from pathlib import Path
import sqlite3
import tempfile
import unittest

from apps.api import mta_human_review as review
from scripts.verify_mta_review_restore import drill, file_sha256


def add_review(root, number, decision=None):
    brief = {"assessment": {"snapshot_sha256": str(number) * 64}}
    request = review.submit(root, "demo", "operator", brief, now=100)
    if decision:
        review.decide(root, "demo", "reviewer", request["request_id"], decision,
                      request["evidence_sha256"], brief, now=101)
    return request


class ReviewRestoreTests(unittest.TestCase):
    def test_online_backup_checks_wal_data_and_restores_reviews(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = add_review(root, 1, "approve")
            source = review.db_path(root)
            writer = sqlite3.connect(source)
            try:
                self.assertEqual(writer.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
                writer.execute("BEGIN")
                writer.execute("SELECT COUNT(*) FROM review_requests").fetchone()
                add_review(root, 2, "reject")
                add_review(root, 3)
                self.assertTrue(source.with_name(source.name + "-wal").stat().st_size > 0)
                source_sha = file_sha256(source)
                result = drill(source, root / "backup" / "mta")
                self.assertEqual(file_sha256(source), source_sha)
            finally:
                writer.close()
            self.assertEqual((result["requests"], result["decisions"], result["approved"], result["rejected"]), (3, 2, 1, 1))
            restored = review.get(root / "backup", "demo", first["request_id"], now=110)
            self.assertEqual(restored["status"], "approved")
            self.assertEqual(restored["evidence_sha256"], first["evidence_sha256"])

    def test_rejects_tampered_evidence_and_preserves_existing_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            add_review(root, 1)
            source = review.db_path(root)
            existing = root / "existing"
            existing.mkdir()
            sentinel = existing / "keep.txt"
            sentinel.write_text("keep", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                drill(source, existing)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")
            with sqlite3.connect(source) as connection:
                connection.execute("UPDATE review_requests SET evidence_json = '{}'")
            connection.close()
            with self.assertRaisesRegex(ValueError, "integrity"):
                drill(source, root / "invalid")
            self.assertFalse((root / "invalid").exists())


if __name__ == "__main__":
    unittest.main()
