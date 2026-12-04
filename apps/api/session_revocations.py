"""Persistent logout records for the local, single-host portal."""

from contextlib import closing
from hashlib import sha256
import sqlite3


def initialize(path):
    with closing(sqlite3.connect(path, timeout=2)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS revoked_sessions (
            token_digest TEXT PRIMARY KEY,
            expires_at INTEGER NOT NULL
        )""")


def revoke(path, token, expires_at, now):
    with closing(sqlite3.connect(path, timeout=2)) as db, db:
        db.execute("DELETE FROM revoked_sessions WHERE expires_at <= ?", (now,))
        db.execute("INSERT OR IGNORE INTO revoked_sessions VALUES (?, ?)",
                   (sha256(token.encode("ascii")).hexdigest(), expires_at))


def is_revoked(path, token):
    with closing(sqlite3.connect(path, timeout=2)) as db:
        row = db.execute("SELECT 1 FROM revoked_sessions WHERE token_digest = ?",
                         (sha256(token.encode("ascii")).hexdigest(),)).fetchone()
        return row is not None
