"""Manage DataNexus access for existing OIDC provider accounts."""

import argparse
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))
from oidc_accounts import Account, initialize_store, provision_account, read_audit, remove_account


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, type=Path, help="Path to the DataNexus OIDC account database")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("init", help="Initialize an empty account database")
    provision = commands.add_parser("set", help="Add an account or update its access")
    provision.add_argument("--subject", required=True)
    provision.add_argument("--username", required=True)
    provision.add_argument("--tenant", required=True)
    provision.add_argument("--role", required=True, choices=("admin", "viewer"))
    provision.add_argument("--actor", help="Operator attribution label, defaults to the local username")
    removal = commands.add_parser("revoke", help="Remove portal access for an OIDC subject")
    removal.add_argument("--subject", required=True)
    removal.add_argument("--actor", help="Operator attribution label, defaults to the local username")
    audit = commands.add_parser("audit", help="Read recent account changes as JSON")
    audit.add_argument("--subject", help="Limit results to a provider subject")
    audit.add_argument("--limit", type=int, default=50)
    args = parser.parse_args()

    try:
        if args.action == "init":
            initialize_store(args.db)
            print("Account database ready.")
        elif args.action == "set":
            changed = provision_account(args.db, args.subject, Account(args.username, args.tenant, args.role), actor=args.actor)
            print("Account access saved." if changed else "Account already has that access.")
        elif args.action == "revoke":
            changed = remove_account(args.db, args.subject, actor=args.actor)
            print("Account access revoked." if changed else "Account does not have portal access.")
        else:
            print(json.dumps(read_audit(args.db, subject=args.subject, limit=args.limit), indent=2))
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.exit(1, f"Account operation failed. {exc}\n")


if __name__ == "__main__":
    main()
