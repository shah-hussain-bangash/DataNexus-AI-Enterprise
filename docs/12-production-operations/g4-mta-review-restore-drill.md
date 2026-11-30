# G4 MTA review database restore drill

Run from the repository root with a local review database and a new private
backup directory.

```powershell
python -m scripts.verify_mta_review_restore --source data/dev/mta/human_review.sqlite3 --output data/dev/review-restore-drill
```

The drill opens the source read-only, uses SQLite online backup to capture a
consistent database, and restores it into an isolated temporary directory.
It verifies SQLite integrity, foreign keys, each evidence fingerprint,
decision validity, and the restored ledger digest. The completed output
contains the backup and a JSON verification summary with counts and hashes.

The database itself contains incident evidence and reviewer identities.
Keep it in private storage. This verifies a local restore and leaves
encrypted backup storage, scheduling, off-host recovery, and recovery targets
as separate production acceptance work.
