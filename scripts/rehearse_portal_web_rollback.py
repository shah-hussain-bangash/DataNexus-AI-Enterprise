"""Verify Portal API rollback through the persistent Next.js web entry point."""

import argparse
from contextlib import contextmanager
from http.cookiejar import CookieJar
from ipaddress import IPv4Network
import json
import os
from pathlib import Path
import socket
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener
from uuid import uuid4

from scripts.rehearse_portal_config_rollback import (
    DATA_ROOT_IN_CONTAINER, TENANT, USERNAME, docker, fixture_credentials,
    local_image_id, seed_approved_review,
)


@contextmanager
def bridge_network(subnet):
    name = f"datanexus-web-rollback-{uuid4().hex}"
    subnet_option = [f"--subnet={subnet}"] if subnet else []
    docker("network", "create", "--driver=bridge", *subnet_option, name)
    try:
        yield name
    finally:
        docker("network", "rm", name)


@contextmanager
def running_container(image, network, settings, *options):
    container = docker(
        "create", "--pull=never", "--network", network,
        *("--env=" + key for key in settings), *options,
        image, env={**os.environ, **settings},
    )
    try:
        docker("start", container)
        yield container
    finally:
        docker("rm", "--force", container)


def api_container(image, network, settings, directory):
    return running_container(
        image, network, {**settings, "DATANEXUS_DATA_ROOT": DATA_ROOT_IN_CONTAINER},
        "--network-alias=api", "--mount",
        f"type=bind,source={directory},target={DATA_ROOT_IN_CONTAINER},readonly",
    )


def loopback_origin():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    return port, f"http://127.0.0.1:{port}"


def fetch(opener, origin, path, payload=None):
    headers = {}
    body = None
    if payload is not None:
        headers = {"Content-Type": "application/json", "Origin": origin}
        body = json.dumps(payload).encode("utf-8")
    try:
        response = opener.open(Request(origin + path, data=body, headers=headers), timeout=15)
    except HTTPError as exc:
        response = exc
    with response:
        status = response.status
        return status, json.load(response) if status in (200, 401, 404) else None


def wait_for(opener, origin, path, wanted, payload=None):
    deadline = monotonic() + 60
    while monotonic() < deadline:
        try:
            status, body = fetch(opener, origin, path, payload)
            if status == wanted:
                return body
            if status not in (502, 503, 504):
                raise RuntimeError(f"{path} returned HTTP {status}, expected {wanted}")
        except (URLError, TimeoutError, ConnectionError):
            pass
        sleep(0.3)
    raise RuntimeError(f"{path} did not become available")


def web_probe(opener, origin, review, *, missing_review=False):
    identity = wait_for(opener, origin, "/api/auth/me", 200)
    if identity != {"username": USERNAME, "tenant_id": TENANT, "role": "admin"}:
        raise RuntimeError("The browser session returned an unexpected identity")
    path = "/api/portal/mta-review/requests/" + review["request_id"]
    wanted = 404 if missing_review else 200
    received = wait_for(opener, origin, path, wanted)
    if not missing_review and received != review:
        raise RuntimeError("The saved review read through the web portal did not match the fixture")
    return {"identity_status": 200, "review_status": wanted, "review_verified": not missing_review}


def rehearse(web_image, known_good, candidate, *, subnet=None):
    web_image, known_good, candidate = map(local_image_id, (web_image, known_good, candidate))
    if known_good == candidate:
        raise ValueError("Use distinct API images")
    password, settings = fixture_credentials()
    opener = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
    port, origin = loopback_origin()
    web_env = {"API_INTERNAL_URL": "http://api:8000", "DATANEXUS_PUBLIC_ORIGIN": origin}

    with TemporaryDirectory(prefix="datanexus-web-rollback-") as directory, bridge_network(subnet) as network:
        review = seed_approved_review(Path(directory))
        with running_container(web_image, network, web_env, "--publish", f"127.0.0.1:{port}:3000"):
            with api_container(known_good, network, settings, directory) as api:
                if docker("port", api):
                    raise RuntimeError("The API should have no host port bindings")
                wait_for(opener, origin, "/api/auth/me", 401)
                login = wait_for(opener, origin, "/api/auth/login", 200,
                                 {"username": USERNAME, "password": password})
                if login != {"ok": True}:
                    raise RuntimeError("Unexpected web sign-in response")
                baseline = web_probe(opener, origin, review)

            with api_container(candidate, network, settings, directory):
                rejected = web_probe(opener, origin, review, missing_review=True)
                started = monotonic()

            with api_container(known_good, network, settings, directory):
                restored = web_probe(opener, origin, review)
                elapsed = monotonic() - started

    return {
        "scope": "local_docker_nextjs_entry_point",
        "status": "rollback_verified",
        "web_image_id": web_image,
        "api_image_id": known_good,
        "rejected_candidate_image_id": candidate,
        "baseline": baseline,
        "rejected_candidate": rejected,
        "restored": restored,
        "session_reused_after_rollback": True,
        "seconds_from_rejection_to_verified_recovery": round(elapsed, 3),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--web-image-id", required=True)
    parser.add_argument("--api-image-id", required=True)
    parser.add_argument("--candidate-api-image-id", required=True)
    parser.add_argument("--subnet", type=IPv4Network, help="Unused private Docker subnet if the default pools are full.")
    args = parser.parse_args()
    try:
        result = rehearse(args.web_image_id, args.api_image_id, args.candidate_api_image_id, subnet=args.subnet)
    except subprocess.CalledProcessError as exc:
        parser.exit(1, f"Docker {exc.cmd[1]} failed (exit {exc.returncode}).\n")
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"Web rollback rehearsal failed: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
