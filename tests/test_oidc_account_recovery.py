from contextlib import closing
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from recover_oidc_accounts import backup_accounts, restore_accounts
from oidc_accounts import Account, initialize_store, provision_account, read_account, read_audit, remove_account


class OIDCAccountRecoveryTests(unittest.TestCase):
    def test_restore_recovers_audit_and_assignments_from_a_live_wal_database(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            current, backup, restored = (folder / name for name in ("accounts.db", "backup.db", "restored.db"))
            initialize_store(current)
            viewer = Account("viewer", "south", "viewer")
            with closing(sqlite3.connect(current)) as serving:
                serving.execute("PRAGMA journal_mode=WAL")
                serving.execute("BEGIN")
                serving.execute("SELECT COUNT(*) FROM oidc_accounts").fetchone()
                provision_account(current, "active", viewer, actor="test-operator")
                provision_account(current, "revoked", Account("former", "north", "admin"), actor="test-operator")
                remove_account(current, "revoked", actor="test-operator")
                self.assertGreater(Path(f"{current}-wal").stat().st_size, 32)
                before_account, before_generation = read_account(current, "active")
                before_audit = read_audit(current)
                saved = backup_accounts(current, backup)
            recovery = restore_accounts(backup, restored, saved["sha256"])
            self.assertEqual((saved["accounts"]["rows"], saved["audit"]["rows"]), (1, 3))
            self.assertEqual(recovery["accounts"], saved["accounts"])
            self.assertEqual(recovery["audit"], saved["audit"])
            self.assertEqual(read_audit(restored), before_audit)
            account, generation = read_account(restored, "active")
            self.assertEqual(account, before_account)
            self.assertNotEqual(generation, before_generation)
            self.assertEqual(read_account(restored, "revoked"), (None, None))
            self.assertEqual(read_account(current, "active"), (before_account, before_generation))
            self.assertEqual(read_account(backup, "active"), (before_account, before_generation))

    def test_checksum_failure_and_existing_destinations_leave_files_unchanged(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            current, backup, restored = (folder / name for name in ("accounts.db", "backup.db", "restored.db"))
            initialize_store(current)
            saved = backup_accounts(current, backup)
            archived_bytes = backup.read_bytes()
            with self.assertRaises(FileExistsError):
                backup_accounts(current, backup)
            self.assertEqual(backup.read_bytes(), archived_bytes)
            with self.assertRaisesRegex(ValueError, "does not match"):
                restore_accounts(backup, restored, "0" * 64)
            self.assertFalse(restored.exists())
            restored.write_bytes(b"existing file")
            with self.assertRaises(FileExistsError):
                restore_accounts(backup, restored, saved["sha256"])
            self.assertEqual(restored.read_bytes(), b"existing file")
