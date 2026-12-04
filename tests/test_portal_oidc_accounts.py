import json
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))
from oidc_accounts import Account, initialize_store, parse_accounts, provision_account, read_account, read_audit, remove_account


class OIDCAccountTests(unittest.TestCase):
    def test_subjects_have_explicit_roles_and_tenants(self):
        accounts = parse_accounts(json.dumps({
            "subject-a": {"username": "operator", "tenant_id": "north", "role": "admin"},
            "subject-b": {"username": "operator", "tenant_id": "south", "role": "viewer"},
        }))
        self.assertEqual(accounts["subject-a"], Account("operator", "north", "admin"))
        self.assertEqual(accounts["subject-b"], Account("operator", "south", "viewer"))
        self.assertNotIn("unlisted-subject", accounts)

    def test_invalid_or_ambiguous_mappings_are_rejected(self):
        account = {"username": "operator", "tenant_id": "north", "role": "viewer"}
        for invalid in ({}, {"": account}, {"a": {**account, "role": "guest"}},
                        {"a": {**account, "tenant_id": ""}}, {"a": account, "b": account}):
            with self.subTest(mapping=invalid), self.assertRaises(ValueError):
                parse_accounts(json.dumps(invalid))
        with self.assertRaisesRegex(ValueError, "duplicate key"):
            parse_accounts('{"a":' + json.dumps(account) + ',"a":' + json.dumps(account) + '}')

    def test_managed_account_keeps_its_generation_for_an_identical_update(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "accounts.sqlite3"
            initialize_store(path)
            viewer = Account("operator", "north", "viewer")
            admin = Account("operator", "north", "admin")
            self.assertTrue(provision_account(path, "operator-id", viewer))
            initial = read_account(path, "operator-id")
            self.assertFalse(provision_account(path, "operator-id", viewer))
            self.assertEqual(read_account(path, "operator-id"), initial)
            self.assertTrue(provision_account(path, "operator-id", admin))
            self.assertNotEqual(read_account(path, "operator-id")[1], initial[1])
            self.assertTrue(remove_account(path, "operator-id"))
            self.assertEqual(read_account(path, "operator-id"), (None, None))
            self.assertTrue(provision_account(path, "operator-id", viewer))
            self.assertNotEqual(read_account(path, "operator-id")[1], initial[1])

    def test_managed_store_denies_duplicate_accounts_and_does_not_create_missing_files(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "accounts.sqlite3"
            viewer = Account("operator", "north", "viewer")
            with self.assertRaises(sqlite3.OperationalError):
                read_account(path, "operator-id")
            self.assertFalse(path.exists())
            initialize_store(path)
            provision_account(path, "operator-id", viewer)
            with self.assertRaises(sqlite3.IntegrityError):
                provision_account(path, "another-id", viewer)
            self.assertEqual(read_account(path, "operator-id")[0], viewer)

    def test_audit_keeps_access_history_and_ignores_no_ops(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "accounts.sqlite3"
            initialize_store(path)
            viewer = Account("operator", "north", "viewer")
            moved = Account("operator", "south", "admin")
            provision_account(path, "operator-id", viewer, actor="reviewer")
            provision_account(path, "operator-id", viewer, actor="reviewer")
            provision_account(path, "operator-id", moved, actor="reviewer")
            remove_account(path, "operator-id", actor="reviewer")
            remove_account(path, "operator-id", actor="reviewer")
            events = read_audit(path, subject="operator-id")
            self.assertEqual([event["action"] for event in events], ["revoke", "update", "grant"])
            self.assertEqual([event["actor"] for event in events], ["reviewer"] * 3)
            self.assertTrue(all(event["occurred_at"].endswith("+00:00") for event in events))
            self.assertEqual(events[0]["before"], moved._asdict())
            self.assertIsNone(events[0]["after"])
            self.assertEqual(events[1]["before"], viewer._asdict())
            self.assertEqual(events[1]["after"], moved._asdict())
            self.assertIsNone(events[2]["before"])
            self.assertEqual(events[2]["after"], viewer._asdict())
            self.assertEqual(read_audit(path, limit=1), events[:1])
            self.assertEqual(read_audit(path, subject="another-id"), [])

    def test_audit_write_failure_rolls_back_access_change(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "accounts.sqlite3"
            initialize_store(path)
            viewer = Account("operator", "north", "viewer")
            provision_account(path, "operator-id", viewer, actor="reviewer")
            initial = read_account(path, "operator-id")
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("""CREATE TRIGGER reject_test_audit BEFORE INSERT ON oidc_account_audit
                    BEGIN SELECT RAISE(ABORT, 'synthetic journal failure'); END""")
            with self.assertRaisesRegex(sqlite3.IntegrityError, "synthetic journal failure"):
                provision_account(path, "operator-id", Account("operator", "north", "admin"), actor="reviewer")
            with self.assertRaisesRegex(sqlite3.IntegrityError, "synthetic journal failure"):
                remove_account(path, "operator-id", actor="reviewer")
            self.assertEqual(read_account(path, "operator-id"), initial)
            self.assertEqual(len(read_audit(path)), 1)

    def test_existing_store_gets_an_audit_table_on_its_first_change(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "accounts.sqlite3"
            initialize_store(path)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("DROP TABLE oidc_account_audit")
            self.assertEqual(read_audit(path), [])
            provision_account(path, "operator-id", Account("operator", "north", "viewer"), actor="reviewer")
            self.assertEqual(read_audit(path)[0]["action"], "grant")
