"""Verify a disposable, loopback-only DataNexus identity provider.

Requires Docker, requests, PyJWT[crypto], and Playwright with Chromium installed.
Run with --report PATH to save a credential-free result. The lab uses
loopback ports 13013 and 13014 and removes its test container and network.
"""

import base64
import argparse
from datetime import datetime, timezone
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
import time
from urllib.parse import parse_qs, urlencode, urlsplit

import jwt
from playwright.sync_api import expect, sync_playwright
import requests


IMAGE = "quay.io/keycloak/keycloak:26.8.2"
ORIGIN = "http://127.0.0.1:13013"
ISSUER = f"{ORIGIN}/realms/datanexus-pilot"
CALLBACK_ORIGIN = "http://127.0.0.1:13014"
CLIENTS = ("datanexus-portal-pilot", "datanexus-reporting-pilot")


class CallbackHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        allowed = {urlsplit(callback(client)).path for client in CLIENTS}
        self.send_response(200 if urlsplit(self.path).path in allowed else 404)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b"Local identity test callback")

    def log_message(self, *_args):
        pass  # Keep authorization codes out of request logs.


def callback(client):
    return f"{CALLBACK_ORIGIN}/{client}/callback"


def realm_config(password, otp_secret):
    clients = [{
        "clientId": client, "protocol": "openid-connect", "publicClient": True,
        "standardFlowEnabled": True, "directAccessGrantsEnabled": False,
        "implicitFlowEnabled": False, "redirectUris": [callback(client)],
        "attributes": {"pkce.code.challenge.method": "S256"},
        "protocolMappers": [{"name": "Authentication methods", "protocol": "openid-connect",
                             "protocolMapper": "oidc-amr-mapper", "config": {"id.token.claim": "true"}}],
    } for client in CLIENTS]
    return {
        "realm": "datanexus-pilot", "enabled": True, "sslRequired": "external",
        "registrationAllowed": False, "browserFlow": "DataNexus browser",
        "otpPolicyType": "totp", "clients": clients,
        "authenticationFlows": [
            {"alias": "DataNexus browser", "providerId": "basic-flow", "topLevel": True,
             "authenticationExecutions": [
                 {"authenticator": "auth-cookie", "requirement": "ALTERNATIVE", "priority": 10},
                 {"flowAlias": "DataNexus password and OTP", "authenticatorFlow": True,
                  "requirement": "ALTERNATIVE", "priority": 20}]},
            {"alias": "DataNexus password and OTP", "providerId": "basic-flow", "topLevel": False,
             "authenticationExecutions": [
                 {"authenticator": "auth-username-password-form", "authenticatorConfig": "password-reference",
                  "requirement": "REQUIRED", "priority": 10},
                 {"authenticator": "auth-otp-form", "authenticatorConfig": "otp-reference",
                  "requirement": "REQUIRED", "priority": 20}]},
        ],
        "authenticatorConfig": [
            {"alias": alias, "config": {"default.reference.value": method, "default.reference.maxAge": "600"}}
            for alias, method in (("password-reference", "pwd"), ("otp-reference", "otp"))
        ],
        "users": [{"username": "synthetic-operator", "enabled": True, "firstName": "Synthetic",
                   "lastName": "Operator", "email": "synthetic@example.invalid", "emailVerified": True,
                   "credentials": [{"type": "password", "value": password, "temporary": False},
                                   {"type": "otp", "userLabel": "Synthetic authenticator",
                                    "secretData": json.dumps({"value": base64.b32encode(otp_secret).decode()}),
                                    "credentialData": json.dumps({"subType": "totp", "digits": 6, "counter": 0,
                                                                 "period": 30, "algorithm": "HmacSHA1",
                                                                 "secretEncoding": "BASE32"})}]}],
    }


def one_time_code(secret):
    counter = (int(time.time()) // 30).to_bytes(8, "big")
    digest = hmac.digest(secret, counter, "sha1")
    offset = digest[-1] & 15
    number = int.from_bytes(digest[offset:offset + 4], "big") & 0x7fffffff
    return f"{number % 1_000_000:06d}"


def begin(metadata, client, prompt):
    verifier, state, nonce = (secrets.token_urlsafe(32) for _ in range(3))
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    query = urlencode({
        "client_id": client, "redirect_uri": callback(client), "response_type": "code", "scope": "openid",
        "state": state, "nonce": nonce, "code_challenge": challenge, "code_challenge_method": "S256",
        "prompt": prompt,
    })
    return f"{metadata['authorization_endpoint']}?{query}", verifier, state, nonce


def finish(http, metadata, client, returned_url, verifier, state, nonce):
    redirect = urlsplit(returned_url)
    expected = urlsplit(callback(client))
    values = parse_qs(redirect.query)
    if (redirect._replace(query="") != expected or values.get("state") != [state]
            or len(values.get("code", [])) != 1):
        raise RuntimeError(f"Expected a successful OIDC callback for {client}")
    response = http.post(metadata["token_endpoint"], data={
        "grant_type": "authorization_code", "client_id": client, "redirect_uri": callback(client),
        "code_verifier": verifier, "code": values["code"][0],
    }, timeout=10, allow_redirects=False)
    response.raise_for_status()
    token = response.json()["id_token"]
    key = jwt.PyJWKClient(metadata["jwks_uri"], timeout=10).get_signing_key_from_jwt(token)
    claims = jwt.decode(token, key.key, algorithms=["RS256"], audience=client, issuer=ISSUER,
                        options={"require": ["exp", "iat", "sub", "nonce"]})
    if claims["nonce"] != nonce or not {"pwd", "otp"}.issubset(claims.get("amr", [])):
        raise RuntimeError("The signed ID token lacks the expected nonce or MFA evidence")
    return claims


def verify(password, otp_secret):
    with requests.Session() as http:
        http.trust_env = False
        deadline = time.monotonic() + 110
        while time.monotonic() < deadline:
            try:
                ready = http.get(f"{ISSUER}/.well-known/openid-configuration", timeout=2)
                if ready.ok:
                    break
            except requests.ConnectionError:
                pass
            time.sleep(1)
        else:
            raise RuntimeError("Keycloak discovery did not become ready")
        metadata = ready.json()
        if metadata.get("issuer") != ISSUER or any(not metadata[field].startswith(f"{ISSUER}/")
                for field in ("authorization_endpoint", "token_endpoint", "jwks_uri")):
            raise RuntimeError("Unexpected identity provider discovery endpoints")

        with sync_playwright() as playwright:
            with playwright.chromium.launch() as chromium:
                page = chromium.new_page()
                page.set_default_timeout(10_000)
                login, verifier, state, nonce = begin(metadata, CLIENTS[0], "login")
                page.goto(login)
                page.locator("#username").fill("synthetic-operator")
                page.locator("#password").fill(password)
                page.locator("#kc-form-login [type=submit]").click()
                otp = page.locator("#otp")
                expect(otp).to_be_visible()
                otp.fill("abcdef")
                page.locator("#kc-otp-login-form [type=submit]").click()
                expect(page.get_by_text("Invalid authenticator code.", exact=True)).to_be_visible()
                otp.fill(one_time_code(otp_secret))
                page.locator("#kc-otp-login-form [type=submit]").click()
                page.wait_for_url(lambda url: url.startswith(f"{callback(CLIENTS[0])}?"))
                first = finish(http, metadata, CLIENTS[0], page.url, verifier, state, nonce)

                silent, verifier, state, nonce = begin(metadata, CLIENTS[1], "none")
                page.goto(silent)
                page.wait_for_url(lambda url: url.startswith(f"{callback(CLIENTS[1])}?"))
                second = finish(http, metadata, CLIENTS[1], page.url, verifier, state, nonce)
        if first["sub"] != second["sub"] or not first.get("sid") or first["sid"] != second.get("sid"):
            raise RuntimeError("The second client did not reuse the same MFA-authenticated session")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subnet", help="Optional Docker subnet for the temporary test network")
    parser.add_argument("--report", type=Path, help="Write the verification result to this file")
    args = parser.parse_args()
    suffix = secrets.token_hex(4)
    container = f"datanexus-identity-{suffix}"
    network = f"{container}-network"
    password, otp_secret = secrets.token_urlsafe(24), secrets.token_bytes(20)
    with TemporaryDirectory(prefix="datanexus-identity-") as folder:
        realm = Path(folder) / "datanexus-pilot-realm.json"
        realm.write_text(json.dumps(realm_config(password, otp_secret)), encoding="utf-8")
        subnet = ["--subnet", args.subnet] if args.subnet else []
        subprocess.run(["docker", "network", "create", *subnet, network],
                       check=True, stdout=subprocess.DEVNULL)
        try:
            subprocess.run(["docker", "run", "-d", "--name", container, "--network", network,
                            "-p", "127.0.0.1:13013:8080", "--mount",
                            f"type=bind,src={realm},dst=/opt/keycloak/data/import/{realm.name},readonly",
                            IMAGE, "start-dev", "--import-realm", f"--hostname={ORIGIN}"],
                           check=True, stdout=subprocess.DEVNULL)
            with ThreadingHTTPServer(("127.0.0.1", 13014), CallbackHandler) as server:
                callback_thread = Thread(target=server.serve_forever, daemon=True)
                callback_thread.start()
                try:
                    verify(password, otp_secret)
                finally:
                    server.shutdown()
                    callback_thread.join()
        finally:
            subprocess.run(["docker", "rm", "-f", container], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["docker", "network", "rm", network], check=True, stdout=subprocess.DEVNULL)

    report = {"checked_utc": datetime.now(timezone.utc).isoformat(), "provider": IMAGE, "scope": "local synthetic identity pilot",
              "checks": {"oidc_discovery": True, "password_requires_otp": True, "invalid_otp_rejected": True,
                         "signed_claims_verified_for_both_clients": True, "same_session_reused_by_second_client": True}}
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
