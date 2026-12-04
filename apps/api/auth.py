"""Local password and opt-in mapped OIDC sessions for DataNexus."""
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
import time

from fastapi import Header, HTTPException
from oidc_accounts import Account, parse_accounts, read_account
import session_revocations

ITERATIONS = 260_000
TTL_SECONDS = 8 * 60 * 60


def session_db_path():
    default = Path(os.getenv("DATANEXUS_DATA_ROOT", "/opt/project/data/dev")) / "portal-sessions.sqlite3"
    return Path(os.getenv("DATANEXUS_SESSION_DB", str(default)))


def encode64(raw):
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode64(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def hash_password(password, salt=None):
    if salt is None:
        salt = os.urandom(16)
    if len(password) < 12:
        raise ValueError("Local administrator password must be at least 12 characters")
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return f"pbkdf2_sha256:{ITERATIONS}:{encode64(salt)}:{encode64(digest)}"


def verify_password(password, stored):
    try:
        algorithm, iterations, salt, expected = stored.split(":")
        rounds = int(iterations)
        if algorithm != "pbkdf2_sha256" or rounds < 200_000 or rounds > 1_000_000:
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), decode64(salt), rounds)
        return hmac.compare_digest(actual, decode64(expected))
    except (ValueError, TypeError):
        return False


def settings():
    secret = os.getenv("DATANEXUS_SESSION_SECRET", "")
    username = os.getenv("DATANEXUS_ADMIN_USERNAME", "")
    digest = os.getenv("DATANEXUS_ADMIN_PASSWORD_HASH", "")
    tenant = os.getenv("DATANEXUS_ADMIN_TENANT", "demo")
    if len(secret) < 64 or not username or not digest or not tenant:
        raise RuntimeError("Portal authentication is not configured. Run scripts/create_portal_env.py.")
    return secret.encode("utf-8"), username, digest, tenant


def oidc_enabled():
    return bool(os.getenv("DATANEXUS_OIDC_ISSUER"))


def oidc_identity(subject, generation=None):
    issuer = os.getenv("DATANEXUS_OIDC_ISSUER")
    parts = [issuer, subject, generation] if generation is not None else [issuer, subject]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def configured_oidc_accounts():
    raw = os.getenv("DATANEXUS_OIDC_ACCOUNTS")
    if raw is not None:
        return parse_accounts(raw)
    subject = os.getenv("DATANEXUS_OIDC_SUBJECT")
    if not subject:
        raise ValueError("Configure an OIDC account mapping")
    _, username, _, tenant = settings()
    return {subject: Account(username, tenant, "admin")}


def managed_account_store():
    path = os.getenv("DATANEXUS_OIDC_ACCOUNTS_DB")
    if path is not None and (not path or os.getenv("DATANEXUS_OIDC_ACCOUNTS") is not None
                             or os.getenv("DATANEXUS_OIDC_SUBJECT")):
        raise ValueError("Select one OIDC account configuration")
    return path


def oidc_account(subject):
    if path := managed_account_store():
        return read_account(path, subject)
    return configured_oidc_accounts().get(subject), None


def issue_token(username, role, tenant, secret, now=None, *, oidc_subject=None, generation=None, ttl=TTL_SECONDS):
    timestamp = int(time.time() if now is None else now)
    payload = {"sub": username, "role": role, "tenant_id": tenant,
               "iat": timestamp, "exp": timestamp + ttl, "aud": "datanexus-portal",
               "jti": secrets.token_urlsafe(16)}
    if oidc_subject is not None:
        payload["oidc_subject"] = oidc_subject
        payload["identity"] = oidc_identity(oidc_subject, generation)
    encoded = encode64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    signature = encode64(hmac.new(secret, encoded.encode("ascii"), hashlib.sha256).digest())
    return encoded + "." + signature


def verify_token(token, secret, now=None):
    try:
        encoded, supplied = token.split(".", 1)
        correct = encode64(hmac.new(secret, encoded.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(supplied, correct):
            return None
        payload = json.loads(decode64(encoded))
        timestamp = int(time.time() if now is None else now)
        if (payload.get("aud") != "datanexus-portal"
                or not isinstance(payload.get("exp"), int)
                or payload["exp"] <= timestamp
                or not isinstance(payload.get("iat"), int)
                or payload["iat"] > timestamp + 30
                or not all(isinstance(payload.get(key), str) and payload[key]
                           for key in ("sub", "role", "tenant_id"))):
            return None
        return payload
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        return None


def authenticate(username, password):
    secret, configured_username, digest, tenant = settings()
    # Verify password even if username differs to reduce timing differences.
    valid_password = verify_password(password, digest)
    if not hmac.compare_digest(username.encode("utf-8"), configured_username.encode("utf-8")) or not valid_password:
        return None
    return issue_token(configured_username, "admin", tenant, secret)


def validated_session(authorization):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required")
    secret, configured_username, _, tenant = settings()
    token = authorization[7:]
    payload = verify_token(token, secret)
    if payload is None:
        raise HTTPException(status_code=401, detail="Session expired or invalid")
    if oidc_enabled():
        subject = payload.get("oidc_subject")
        if (subject is None and os.getenv("DATANEXUS_OIDC_ACCOUNTS") is None
                and os.getenv("DATANEXUS_OIDC_ACCOUNTS_DB") is None):
            # Keep sessions issued by the earlier one-account pilot usable.
            subject = os.getenv("DATANEXUS_OIDC_SUBJECT")
        try:
            account, generation = oidc_account(subject)
        except (OSError, sqlite3.Error, ValueError) as exc:
            raise HTTPException(status_code=503, detail="OIDC account directory unavailable") from exc
        if (not account or payload.get("identity") != oidc_identity(subject, generation)
                or account != Account(payload["sub"], payload["tenant_id"], payload["role"])):
            raise HTTPException(status_code=401, detail="Session expired or invalid")
    elif (payload["sub"] != configured_username or payload["tenant_id"] != tenant
            or payload["role"] != "admin" or "identity" in payload):
        raise HTTPException(status_code=401, detail="Session expired or invalid")
    return token, payload


def require_user(authorization: str | None = Header(default=None)):
    token, payload = validated_session(authorization)
    try:
        if session_revocations.is_revoked(session_db_path(), token):
            raise HTTPException(status_code=401, detail="Session ended")
    except sqlite3.Error as exc:
        raise HTTPException(status_code=503, detail="Session store unavailable") from exc
    return {"username": payload["sub"], "role": payload["role"], "tenant_id": payload["tenant_id"]}


def end_session(authorization: str | None = Header(default=None)):
    try:
        token, payload = validated_session(authorization)
    except HTTPException as exc:
        if exc.status_code == 401:
            return
        raise
    try:
        session_revocations.revoke(session_db_path(), token, payload["exp"], int(time.time()))
    except sqlite3.Error as exc:
        raise HTTPException(status_code=503, detail="Session store unavailable") from exc
