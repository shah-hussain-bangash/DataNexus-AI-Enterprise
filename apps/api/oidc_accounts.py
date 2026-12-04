"""Explicit subject-to-account mapping for the local OIDC pilot."""

from contextlib import closing
from datetime import datetime, timezone
from functools import lru_cache
from getpass import getuser
import json
from pathlib import Path
import re
import secrets
import sqlite3
from typing import NamedTuple


class Account(NamedTuple):
    username: str
    tenant_id: str
    role: str


def validated_account(subject, value):
    if not subject or len(subject) > 255 or subject != subject.strip():
        raise ValueError("OIDC account configuration contains an invalid subject")
    if not isinstance(value, dict) or value.keys() != {"username", "tenant_id", "role"}:
        raise ValueError("Each OIDC account needs username, tenant_id and role")
    account = Account(**value)
    if (account.role not in ("admin", "viewer") or not all(
            isinstance(item, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,100}", item)
            for item in (account.username, account.tenant_id))):
        raise ValueError("OIDC account configuration contains an invalid role, name or tenant")
    return account


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("OIDC account configuration contains a duplicate key")
        result[key] = value
    return result


@lru_cache(maxsize=8)
def parse_accounts(raw):
    values = json.loads(raw, object_pairs_hook=unique_object)
    if not isinstance(values, dict) or not values:
        raise ValueError("OIDC account configuration must be a nonempty object")
    account_names = set()
    result = {}
    for subject, value in values.items():
        account = validated_account(subject, value)
        key = (account.tenant_id, account.username)
        if key in account_names:
            raise ValueError("Two OIDC subjects map to the same tenant username")
        account_names.add(key)
        result[subject] = account
    return result


def initialize_store(path):
    with closing(sqlite3.connect(path, timeout=2)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS oidc_accounts (
            subject TEXT PRIMARY KEY NOT NULL,
            username TEXT NOT NULL,
            tenant_id TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('admin', 'viewer')),
            generation TEXT NOT NULL,
            UNIQUE (tenant_id, username)
        )""")
        initialize_audit(db)


def open_store(path, write=False):
    mode = "rw" if write else "ro"
    return sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode={mode}", uri=True, timeout=2)


def read_account(path, subject):
    with closing(open_store(path)) as db:
        row = db.execute("SELECT username, tenant_id, role, generation FROM oidc_accounts WHERE subject = ?",
                         (subject,)).fetchone()
    return (Account(*row[:3]), row[3]) if row is not None else (None, None)


def initialize_audit(db):
    db.execute("""CREATE TABLE IF NOT EXISTS oidc_account_audit (
        event_id INTEGER PRIMARY KEY,
        occurred_at TEXT NOT NULL,
        actor TEXT NOT NULL,
        subject TEXT NOT NULL,
        action TEXT NOT NULL CHECK (action IN ('grant', 'update', 'revoke')),
        before_account TEXT,
        after_account TEXT
    )""")


def record_change(db, actor, subject, action, before, after):
    timestamp = datetime.now(timezone.utc).isoformat()
    initialize_audit(db)  # Add the journal to stores created before auditing was available.
    db.execute("""INSERT INTO oidc_account_audit
        (occurred_at, actor, subject, action, before_account, after_account) VALUES (?, ?, ?, ?, ?, ?)""",
               (timestamp, actor, subject, action,
                json.dumps(before._asdict()) if before else None,
                json.dumps(after._asdict()) if after else None))


def operator_label(actor):
    actor = getuser() if actor is None else actor
    if not isinstance(actor, str) or not actor.strip() or len(actor) > 128 or not actor.isprintable():
        raise ValueError("The operator label must contain 1 to 128 printable characters")
    return actor.strip()


def provision_account(path, subject, account, *, actor=None):
    account = validated_account(subject, account._asdict())
    actor = operator_label(actor)
    with closing(open_store(path, write=True)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("SELECT username, tenant_id, role FROM oidc_accounts WHERE subject = ?",
                           (subject,)).fetchone()
        if prior == account:
            return False
        db.execute("""INSERT INTO oidc_accounts VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(subject) DO UPDATE SET username = excluded.username, tenant_id = excluded.tenant_id,
                role = excluded.role, generation = excluded.generation""",
                   (subject, *account, secrets.token_hex(16)))
        record_change(db, actor, subject, "update" if prior else "grant", Account(*prior) if prior else None, account)
        return True


def remove_account(path, subject, *, actor=None):
    actor = operator_label(actor)
    with closing(open_store(path, write=True)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("DELETE FROM oidc_accounts WHERE subject = ? RETURNING username, tenant_id, role",
                           (subject,)).fetchone()
        if prior is None:
            return False
        record_change(db, actor, subject, "revoke", Account(*prior), None)
        return True


def read_audit(path, *, subject=None, limit=50):
    if not 1 <= limit <= 500:
        raise ValueError("Audit limit must be between 1 and 500")
    with closing(open_store(path)) as db:
        existing = db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'oidc_account_audit'").fetchone()
        if existing is None:
            return []
        statement = "SELECT event_id, occurred_at, actor, subject, action, before_account, after_account FROM oidc_account_audit"
        scope, parameters = (" WHERE subject = ?", (subject, limit)) if subject is not None else ("", (limit,))
        rows = db.execute(statement + scope + " ORDER BY event_id DESC LIMIT ?", parameters).fetchall()
    return [{"event_id": event, "occurred_at": occurred, "actor": actor, "subject": subject_id, "action": action,
             "before": json.loads(before) if before else None, "after": json.loads(after) if after else None}
            for event, occurred, actor, subject_id, action, before, after in rows]
