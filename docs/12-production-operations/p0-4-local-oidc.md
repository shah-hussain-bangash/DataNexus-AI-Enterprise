# P0.4 Local portal sign-in with Keycloak

The opt-in OIDC mode links each configured Keycloak subject to a DataNexus username, role and tenant. DataNexus requires both `pwd` and `otp` in the signed ID token. The local password sign-in endpoint is disabled in this mode. Portal sign-out ends the DataNexus session. The identity provider manages its own sign-in session.

## Configure the local pilot

Register an OpenID Connect public client with the authorization code flow, S256 PKCE, and the exact redirect URI `<portal-origin>/api/auth/oidc/callback`. Disable implicit and direct access grants. Require password and OTP in the Keycloak browser flow and include both authentication method references in the ID token. Use the realm user's immutable `sub` value for the subject mapping.

| Setting | Process | Value |
| --- | --- | --- |
| `DATANEXUS_OIDC_ISSUER` | Web and API | Exact realm issuer without a trailing slash |
| `DATANEXUS_PUBLIC_ORIGIN` | Web and API | Exact origin of the portal without a trailing slash |
| `DATANEXUS_OIDC_CLIENT_ID` | API | Keycloak client ID |
| `DATANEXUS_OIDC_ACCOUNTS` | API | JSON object keyed by immutable provider subject |
| `DATANEXUS_OIDC_SUBJECT` | API | Single-account fallback when `DATANEXUS_OIDC_ACCOUNTS` is unset |
| `DATANEXUS_OIDC_ACCOUNTS_DB` | API | Existing SQLite account store for changes without restarting the API |

Each mapped subject needs a `username`, `tenant_id`, and `role` of `admin` or `viewer`. Both roles can read their own tenant's aviation data and quality summaries. The audit endpoint requires `admin`. The legacy NYC TLC and MTA files are available to administrators of `DATANEXUS_ADMIN_TENANT`, the local workspace that owns those files.

```json
{
  "<operator-subject>": {"username": "operator", "tenant_id": "north", "role": "admin"},
  "<analyst-subject>": {"username": "analyst", "tenant_id": "south", "role": "viewer"}
}
```

Keep the API's existing session configuration, including the signing key, local administrator, password hash and tenant. Sign-in attempts use the same writable SQLite directory as logout records. OIDC requires HTTPS for the portal and provider outside `127.0.0.1` testing. The API needs access to the provider at its configured issuer URL.

Leave the issuer unset in both processes to use the local username and password form.

## Manage portal access without restarting the API

Initialize a local database and assign access using the existing provider user's immutable subject.

```powershell
python scripts/manage_oidc_accounts.py --db data/dev/portal-oidc-accounts.sqlite3 init
python scripts/manage_oidc_accounts.py --db data/dev/portal-oidc-accounts.sqlite3 set --subject "$env:PILOT_OIDC_SUBJECT" --username analyst --tenant south --role viewer
```

Set `DATANEXUS_OIDC_ACCOUNTS_DB` to the database path as seen by the API. For the default Docker Compose mount, the path is `/opt/project/data/dev/portal-oidc-accounts.sqlite3`. Select one account configuration. Leave `DATANEXUS_OIDC_ACCOUNTS` and `DATANEXUS_OIDC_SUBJECT` unset when using the database.

Use `set` with the new role or tenant to change access. Use `revoke --subject "$env:PILOT_OIDC_SUBJECT"` to remove portal access. Both commands take effect on the account's next API request. Repeating an identical assignment preserves existing sessions. A changed or removed assignment ends existing portal sessions. Recreating the assignment requires a fresh portal sign-in. Keycloak account creation and production identity approval are separate work.

## Review account access changes

The same database transaction saves the access change and a UTC audit entry with the old and new assignments. The journal records actual grants, updates and revocations. For operator attribution, the tool uses the local username by default and accepts an explicit `--actor` label on `set` and `revoke`.

```powershell
python scripts/manage_oidc_accounts.py --db data/dev/portal-oidc-accounts.sqlite3 audit --subject "$env:PILOT_OIDC_SUBJECT" --limit 25
```

The journal starts with changes made by the updated tool. Keep the database under restricted filesystem access. The operator label and journal inherit the trust of the local machine and its filesystem permissions.

## Back up and rehearse recovery

The recovery tool takes a consistent SQLite snapshot of the managed account directory and its audit history. Both operations require a new destination file. Keep the backup SHA-256 from the backup report separately, alongside the timestamp and recovery evidence.

```powershell
python scripts/recover_oidc_accounts.py backup --source data/dev/portal-oidc-accounts.sqlite3 --destination data/dev/portal-oidc-backup.sqlite3
python scripts/recover_oidc_accounts.py restore --source data/dev/portal-oidc-backup.sqlite3 --destination data/dev/portal-oidc-recovered.sqlite3 --sha256 "$env:OIDC_BACKUP_SHA256"
```

Restore rebuilds the directory and audit history at the new path and assigns new session generations. A portal using the recovered database requires every account to sign in again. Before using recovered assignments, reconcile grants and revocations made after the snapshot against the current approved access list. The database and backup contain tenant account assignments and audit metadata. Store both in a restricted location.
