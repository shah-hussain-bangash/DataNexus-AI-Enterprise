import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import sys

API = Path(__file__).resolve().parents[1] / "apps" / "api"
sys.path.insert(0, str(API))
import session_revocations


class SessionRevocationTests(unittest.TestCase):
    def test_logout_persists_without_storing_the_session_token(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sessions.sqlite3"
            session_revocations.initialize(path)
            first = "first.local-session"
            second = "second.local-session"

            session_revocations.revoke(path, first, expires_at=30, now=10)
            session_revocations.revoke(path, first, expires_at=30, now=11)
            session_revocations.initialize(path)

            self.assertTrue(session_revocations.is_revoked(path, first))
            self.assertFalse(session_revocations.is_revoked(path, second))
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM revoked_sessions").fetchone()[0], 1)
            self.assertNotIn(first.encode(), path.read_bytes())

            session_revocations.revoke(path, second, expires_at=50, now=30)
            self.assertFalse(session_revocations.is_revoked(path, first))
            self.assertTrue(session_revocations.is_revoked(path, second))
