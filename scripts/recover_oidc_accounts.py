"""Back up a local DataNexus OIDC account store and restore it to a new database."""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import sys
from tempfile import TemporaryDirectory
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))
from oidc_accounts import initialize_store, open_store, validated_account


def assignments(db):
    return db.execute("SELECT subject, username, tenant_id, role FROM oidc_accounts ORDER BY subject")


def audit_entries(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'oidc_account_audit'").fetchone():
        return iter(())
    return db.execute("""SELECT event_id, occurred_at, actor, subject, action, before_account, after_account
        FROM oidc_account_audit ORDER BY event_id""")


def row_digest(rows):
    digest = hashlib.sha256()
    count = 0
    for row in rows:
        digest.update(json.dumps(row, separators=(",", ":"), ensure_ascii=True).encode() + b"\n")
        count += 1
    return {"rows": count, "sha256": digest.hexdigest()}


def checked_snapshot(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite integrity check failed")
    return {"accounts": row_digest(assignments(db)), "audit": row_digest(audit_entries(db))}


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def backup_accounts(source, destination):
    destination = Path(destination)
    with TemporaryDirectory(prefix=".oidc-backup-", dir=destination.parent) as directory:
        staged = Path(directory) / "backup.sqlite3"
        deadline = time.monotonic() + 15

        def check_progress(_status, _remaining, _total):
            if time.monotonic() > deadline:
                raise TimeoutError("The SQLite online backup timed out")

        with closing(open_store(source)) as current, closing(sqlite3.connect(staged)) as archive:
            current.backup(archive, pages=128, progress=check_progress, sleep=0.1)
            archive.execute("PRAGMA journal_mode=DELETE")
            snapshot = checked_snapshot(archive)
        digest = file_digest(staged)
        os.link(staged, destination)  # Publish only a complete backup, without replacing an existing file.
    return {"operation": "backup", "sha256": digest, **snapshot}


def restore_accounts(source, destination, expected_sha256):
    if not re.fullmatch(r"[0-9A-Fa-f]{64}", expected_sha256):
        raise ValueError("Expected a 64-character SHA-256 digest from the backup report")
    destination = Path(destination)
    with TemporaryDirectory(prefix=".oidc-restore-", dir=destination.parent) as directory:
        archive_path = Path(directory) / "verified-backup.sqlite3"
        restored = Path(directory) / "restored.sqlite3"
        shutil.copyfile(source, archive_path)
        if file_digest(archive_path) != expected_sha256.lower():
            raise ValueError("Backup SHA-256 does not match the expected digest")
        with closing(open_store(archive_path)) as archive:
            snapshot = checked_snapshot(archive)
            initialize_store(restored)
            with closing(open_store(restored, write=True)) as target, target:
                for subject, username, tenant_id, role in assignments(archive):
                    account = validated_account(subject, {"username": username, "tenant_id": tenant_id, "role": role})
                    target.execute("INSERT INTO oidc_accounts VALUES (?, ?, ?, ?, ?)",
                                   (subject, *account, secrets.token_hex(16)))
                target.executemany("INSERT INTO oidc_account_audit VALUES (?, ?, ?, ?, ?, ?, ?)", audit_entries(archive))
                if checked_snapshot(target) != snapshot:
                    raise ValueError("Restored assignments or audit history differ from the verified backup")
        os.link(restored, destination)
    return {"operation": "restore", "backup_sha256": expected_sha256.lower(), "session_generations_rotated": True, **snapshot}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    backup = commands.add_parser("backup", help="Create a verified SQLite backup at a new path")
    backup.add_argument("--source", type=Path, required=True)
    backup.add_argument("--destination", type=Path, required=True)
    restore = commands.add_parser("restore", help="Verify a backup and rebuild the account store at a new path")
    restore.add_argument("--source", type=Path, required=True)
    restore.add_argument("--destination", type=Path, required=True)
    restore.add_argument("--sha256", required=True, help="SHA-256 printed when the backup was created")
    args = parser.parse_args()
    try:
        report = (backup_accounts(args.source, args.destination) if args.action == "backup"
                  else restore_accounts(args.source, args.destination, args.sha256))
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.exit(1, f"Account recovery failed. {exc}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
