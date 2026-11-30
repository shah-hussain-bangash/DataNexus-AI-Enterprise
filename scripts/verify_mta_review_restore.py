"""Back up the MTA review ledger and verify an isolated restore."""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import time

from apps.api.mta_human_review import connect, present


def inspect_ledger(path):
    digest = hashlib.sha256()
    counts = {"requests": 0, "decisions": 0, "approved": 0, "rejected": 0}
    with closing(connect(path, readonly=True)) as connection:
        if [row[0] for row in connection.execute("PRAGMA integrity_check")] != ["ok"]:
            raise ValueError("SQLite integrity check failed")
        if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("SQLite foreign key check failed")
        rows = connection.execute(
            """SELECT r.*, d.reviewer, d.decision, d.decided_at
               FROM review_requests r LEFT JOIN review_decisions d ON r.id = d.request_id
               ORDER BY r.id"""
        )
        for row in rows:
            request = present(row, now=0)
            counts["requests"] += 1
            if row["decision"] is not None:
                if (request["decision"] is None
                        or row["submitter"].casefold() == row["reviewer"].casefold()
                        or not row["created_at"] <= row["decided_at"] < row["expires_at"]):
                    raise ValueError("Invalid recorded review decision")
                counts["decisions"] += 1
                counts[request["status"]] += 1
            digest.update((json.dumps(list(row), separators=(",", ":")) + "\n").encode("utf-8"))
    return {**counts, "ledger_sha256": digest.hexdigest()}


def file_sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def drill(source, output):
    source = Path(source).resolve(strict=True)
    output = Path(output).resolve()
    if not source.is_file():
        raise ValueError("The source must be an existing review ledger file")
    if output.exists():
        raise FileExistsError("Choose a new backup directory")
    output.parent.mkdir(parents=True, exist_ok=True)

    started = time.monotonic()
    deadline = started + 30

    def check_deadline(status, remaining, total):
        if time.monotonic() >= deadline:
            raise TimeoutError("SQLite backup exceeded 30 seconds")

    with TemporaryDirectory(prefix=".review-drill-", dir=output.parent) as temporary:
        scratch = Path(temporary)
        backup = scratch / "human_review.sqlite3"
        with closing(connect(source, readonly=True)) as origin, closing(sqlite3.connect(backup)) as target:
            origin.backup(target, pages=128, sleep=0.1, progress=check_deadline)
            target.execute("PRAGMA journal_mode=DELETE")

        backup_state = inspect_ledger(backup)
        backup_sha = file_sha256(backup)
        restored = scratch / "restored" / backup.name
        restored.parent.mkdir()
        shutil.copyfile(backup, restored)
        if file_sha256(restored) != backup_sha or inspect_ledger(restored) != backup_state:
            raise ValueError("The isolated restore did not match the backup")

        result = {
            "status": "verified_local_restore",
            **backup_state,
            "backup_sha256": backup_sha,
            "duration_seconds": round(time.monotonic() - started, 3),
        }
        manifest = scratch / "restore-evidence.json"
        manifest.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        output.mkdir(exist_ok=False)
        os.replace(backup, output / backup.name)
        os.replace(manifest, output / manifest.name)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New directory for the backup and verification summary.")
    args = parser.parse_args()
    print(json.dumps(drill(args.source, args.output), indent=2))


if __name__ == "__main__":
    main()
