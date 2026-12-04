"""Opt-in identity provider verification for the local OIDC pilot."""

from contextlib import closing
from functools import lru_cache
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from fastapi import HTTPException
import jwt

from auth import encode64, session_db_path

ATTEMPT_TTL = 300


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def trusted_url(value):
    url = urlsplit(value)
    if (url.hostname and not (url.username or url.password or url.fragment or url.query)
            and (url.scheme == "https" or (url.scheme == "http" and url.hostname == "127.0.0.1"))):
        return url
    raise ValueError("OIDC requires HTTPS or an IPv4 loopback URL")


def config():
    issuer = os.getenv("DATANEXUS_OIDC_ISSUER", "")
    client = os.getenv("DATANEXUS_OIDC_CLIENT_ID", "")
    origin = os.getenv("DATANEXUS_PUBLIC_ORIGIN", "")
    if not issuer:
        raise HTTPException(404, "Enterprise sign-in is disabled")
    if not client or issuer.endswith("/") or trusted_url(origin).path:
        raise ValueError("Incomplete OIDC configuration")
    trusted_url(issuer)
    return issuer, client, origin + "/api/auth/oidc/callback"


def read_json(url, form=None):
    data = urlencode(form).encode() if form else None
    with build_opener(NoRedirects()).open(Request(url, data=data), timeout=5) as response:
        return json.loads(response.read(256 * 1024))


@lru_cache(maxsize=8)
def discovery(issuer, _minute):
    document = read_json(issuer + "/.well-known/openid-configuration")
    base = trusted_url(issuer)
    if document["issuer"] != issuer:
        raise ValueError("Unexpected discovery issuer")
    for name in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
        endpoint = trusted_url(document[name])
        if (endpoint.scheme, endpoint.netloc) != (base.scheme, base.netloc):
            raise ValueError("Unexpected OIDC endpoint origin")
    return document


def initialize(path):
    with closing(sqlite3.connect(path, timeout=2)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS oidc_attempts (
            digest TEXT PRIMARY KEY, state TEXT NOT NULL, nonce TEXT NOT NULL,
            verifier TEXT NOT NULL, expires_at INTEGER NOT NULL
        )""")


def start():
    issuer, client, callback = config()
    now = int(time.time())
    metadata = discovery(issuer, now // 60)
    attempt, verifier, state, nonce = (secrets.token_urlsafe(32) for _ in range(4))
    digest = hashlib.sha256(attempt.encode()).hexdigest()
    challenge = encode64(hashlib.sha256(verifier.encode()).digest())
    with closing(sqlite3.connect(session_db_path(), timeout=2)) as db, db:
        db.execute("DELETE FROM oidc_attempts WHERE expires_at <= ?", (now,))
        db.execute("INSERT INTO oidc_attempts VALUES (?, ?, ?, ?, ?)",
                   (digest, state, nonce, verifier, now + ATTEMPT_TTL))
    params = {"client_id": client, "redirect_uri": callback, "response_type": "code", "scope": "openid",
              "nonce": nonce, "state": state, "code_challenge": challenge, "code_challenge_method": "S256"}
    return {"attempt": attempt, "url": metadata["authorization_endpoint"] + "?" + urlencode(params)}


def finish(attempt, state, code):
    issuer, client, callback = config()
    now = int(time.time())
    digest = hashlib.sha256(attempt.encode()).hexdigest()
    with closing(sqlite3.connect(session_db_path(), timeout=2)) as db, db:
        saved = db.execute("DELETE FROM oidc_attempts WHERE digest = ? AND state = ? AND expires_at > ? "
                           "RETURNING nonce, verifier", (digest, state, now)).fetchone()
    if saved is None:
        raise HTTPException(401, "Invalid or expired OIDC attempt")
    nonce, verifier = saved
    metadata = discovery(issuer, now // 60)
    token = read_json(metadata["token_endpoint"], {
        "grant_type": "authorization_code", "client_id": client, "redirect_uri": callback,
        "code": code, "code_verifier": verifier,
    })["id_token"]
    signing_keys = jwt.PyJWKSet.from_dict(read_json(metadata["jwks_uri"]))
    kid = jwt.get_unverified_header(token).get("kid")
    key = next((entry.key for entry in signing_keys.keys if entry.key_id == kid and entry.public_key_use == "sig"), None)
    if not key:
        raise HTTPException(401, "Unrecognized OIDC signing key")
    claims = jwt.decode(token, key, algorithms=["RS256"], audience=client, issuer=issuer,
                        options={"require": ["sub", "iat", "exp", "nonce", "amr"], "strict_aud": True})
    if (not isinstance(claims["sub"], str) or not claims["sub"]
            or not hmac.compare_digest(str(claims["nonce"]), nonce)
            or not isinstance(claims["amr"], list) or not all(method in claims["amr"] for method in ("pwd", "otp"))):
        raise HTTPException(401, "OIDC account or MFA policy rejected the sign-in")
    return claims["sub"], claims["exp"]
