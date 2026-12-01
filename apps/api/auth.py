"""Signed sessions for the local administrator and optional hosted demo visitor.

Uses PBKDF2-HMAC SHA256 credential verification and short-lived HMAC-signed
tokens. NOT enterprise SSO, multi-user RBAC, MFA or identity federation.
"""
import base64
import hashlib
import hmac
import json
import os
import time

from fastapi import Header, HTTPException

ITERATIONS = 260_000
TTL_SECONDS = 8 * 60 * 60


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


def issue_token(username, role, tenant, secret, now=None):
    timestamp = int(time.time() if now is None else now)
    payload = {"sub": username, "role": role, "tenant_id": tenant,
               "iat": timestamp, "exp": timestamp + TTL_SECONDS, "aud": "datanexus-portal"}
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


def accounts(admin_username, admin_digest):
    configured = {admin_username: ("admin", admin_digest)}
    visitor_digest = os.getenv("DATANEXUS_DEMO_VIEWER_PASSWORD_HASH")
    if visitor_digest and admin_username != "demo":
        configured["demo"] = ("demo_viewer", visitor_digest)
    return configured


def authenticate(username, password):
    secret, admin_username, admin_digest, tenant = settings()
    account = accounts(admin_username, admin_digest).get(username)
    # Always verify a password hash, even for an unknown username.
    valid_password = verify_password(password, account[1] if account else admin_digest)
    if account is None or not valid_password:
        return None
    return issue_token(username, account[0], tenant, secret)


def require_user(authorization: str | None = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required")
    secret, admin_username, admin_digest, tenant = settings()
    payload = verify_token(authorization[7:], secret)
    if payload is None or payload["tenant_id"] != tenant:
        raise HTTPException(status_code=401, detail="Session expired or invalid")
    account = accounts(admin_username, admin_digest).get(payload["sub"])
    if account is None or payload["role"] != account[0]:
        raise HTTPException(status_code=401, detail="Session expired or invalid")
    return {"username": payload["sub"], "role": account[0], "tenant_id": tenant}
