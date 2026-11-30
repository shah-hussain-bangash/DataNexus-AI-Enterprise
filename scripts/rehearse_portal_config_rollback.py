"""Rehearse a Portal API configuration or image rollback in disposable Docker containers."""

import argparse
from contextlib import contextmanager
import json
import os
import re
import secrets
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from apps.api.auth import hash_password
from apps.api import mta_human_review
from scripts.verify_mta_review_restore import file_sha256


DOCKER_TIMEOUT = 30
OPENER = build_opener(ProxyHandler({}))
USERNAME = "rollback_fixture"
TENANT = "rollback_demo"
DATA_ROOT_IN_CONTAINER = "/opt/project/data/dev"


def docker(*args, env=None):
    return subprocess.run(
        ["docker", *args], env=env, check=True, capture_output=True,
        text=True, timeout=DOCKER_TIMEOUT,
    ).stdout.strip()


@contextmanager
def container(image_id, settings, host_port=None, *, data_root=None):
    port = "" if host_port is None else str(host_port)
    mount = []
    if data_root is not None:
        settings = {**settings, "DATANEXUS_DATA_ROOT": DATA_ROOT_IN_CONTAINER}
        mount = ["--mount", f"type=bind,source={data_root},target={DATA_ROOT_IN_CONTAINER},readonly"]
    setup = ["--env=" + key for key in settings]
    identity = docker(
        "create", "--pull=never", "--publish", f"127.0.0.1:{port}:8000",
        *mount, *setup, image_id, env={**os.environ, **settings},
    )
    try:
        docker("start", identity)
        binding = docker("port", identity, "8000/tcp")
        match = re.fullmatch(r"127\.0\.0\.1:(\d+)", binding)
        if not match:
            raise RuntimeError("Expected a single loopback port binding")
        yield int(match[1])
    finally:
        docker("rm", "--force", identity)


def request(port, path, *, payload=None, token=None):
    headers = {}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    call = Request(f"http://127.0.0.1:{port}{path}", data=data, headers=headers)
    try:
        response = OPENER.open(call, timeout=2)
    except HTTPError as exc:
        response = exc
    with response:
        return response.status, json.load(response)


def wait_for_health(port):
    deadline = monotonic() + 20
    while monotonic() < deadline:
        try:
            status, body = request(port, "/health")
            if status == 200 and body.get("status") == "ok":
                return status
        except (URLError, TimeoutError, ConnectionError):
            pass
        sleep(0.25)
    raise RuntimeError("Portal API health did not become ready")


def probe(port, password, *, check_metrics=False, expected_review=None):
    health = wait_for_health(port)
    login, body = request(port, "/auth/login", payload={"username": USERNAME, "password": password})
    result = {"health_status": health, "login_status": login}
    if login == 200:
        token = body["access_token"]
        identity, user = request(port, "/auth/me", token=token)
        result["identity_status"] = identity
        result["identity_verified"] = user == {"username": USERNAME, "tenant_id": TENANT, "role": "admin"}
    result["ready"] = result.get("identity_status") == 200 and result["identity_verified"]
    if check_metrics and result["ready"]:
        status, metrics = request(port, "/api/v1/operations/request-metrics", token=token)
        result["request_metrics_status"] = status
        result["ready"] = status == 200 and metrics.get("scope") == "single_api_process_since_start"
    if expected_review is not None and result.get("identity_status") == 200:
        path = "/api/v1/mta/review-requests/" + expected_review["request_id"]
        status, review = request(port, path, token=token)
        result["review_status"] = status
        result["review_verified"] = status == 200 and review == expected_review
        result["ready"] = result["ready"] and result["review_verified"]
    return result


def local_image_id(value):
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", value):
        raise ValueError("Provide the immutable local Docker image ID from docker build --iidfile")
    return docker("image", "inspect", "--format", "{{.Id}}", value)


def fixture_credentials():
    password = secrets.token_hex(24)
    return password, {
        "DATANEXUS_ADMIN_USERNAME": USERNAME,
        "DATANEXUS_ADMIN_TENANT": TENANT,
        "DATANEXUS_ADMIN_PASSWORD_HASH": hash_password(password),
        "DATANEXUS_SESSION_SECRET": secrets.token_hex(48),
        "DATANEXUS_AUDIT_REQUIRED": "false",
    }


def rehearse(image_id, candidate_image_id=None, *, data_root=None, expected_review=None):
    image_id = local_image_id(image_id)
    image_rollback = candidate_image_id is not None
    candidate_id = local_image_id(candidate_image_id) if image_rollback else image_id
    if image_rollback and candidate_id == image_id:
        raise ValueError("Image rollback requires two distinct local images")

    password, known_good = fixture_credentials()
    candidate = known_good if image_rollback else {**known_good, "DATANEXUS_ADMIN_PASSWORD_HASH": ""}
    probe_options = {"check_metrics": image_rollback, "expected_review": expected_review}
    with container(image_id, known_good, data_root=data_root) as port:
        baseline = probe(port, password, **probe_options)
        if not baseline["ready"]:
            raise RuntimeError("The known-good deployment failed its readiness probe")

    with container(candidate_id, candidate, host_port=port, data_root=data_root) as candidate_port:
        rejected = probe(candidate_port, password, **probe_options)
        expected_failure = (
            rejected.get("request_metrics_status") == 404 if image_rollback
            else rejected["login_status"] == 503
        )
        if not expected_failure or rejected["ready"]:
            raise RuntimeError("The candidate did not reproduce the expected readiness failure")
        if expected_review is not None and not rejected.get("review_verified"):
            raise RuntimeError("The candidate could not read the saved review decision")
        recovery_start = monotonic()

    with container(image_id, known_good, host_port=port, data_root=data_root) as restored_port:
        restored = probe(restored_port, password, **probe_options)
        recovery_seconds = monotonic() - recovery_start
        if not restored["ready"]:
            raise RuntimeError("The previous deployment failed its readiness probe after restoration")

    result = {
        "scope": ("local_docker_portal_api_image_rollback" if image_rollback
                  else "local_docker_portal_api_config_rollback"),
        "status": "rollback_verified",
        "image_id": image_id,
        "baseline": baseline,
        "rejected_candidate": rejected,
        "restored": restored,
        "seconds_from_rejection_to_verified_recovery": round(recovery_seconds, 3),
    }
    if image_rollback:
        result["rejected_candidate_image_id"] = candidate_id
    return result


def seed_approved_review(directory):
    brief = {"assessment": {"snapshot_sha256": "a" * 64}}
    review = mta_human_review.submit(directory, TENANT, USERNAME, brief)
    return mta_human_review.decide(
        directory, TENANT, "rollback_reviewer", review["request_id"],
        "approve", review["evidence_sha256"], brief,
    )


def rehearse_with_review_ledger(image_id, candidate_image_id):
    if candidate_image_id is None:
        raise ValueError("Review ledger verification requires a separate candidate image")
    with TemporaryDirectory(prefix="datanexus-rollback-ledger-") as directory:
        expected = seed_approved_review(directory)
        database = mta_human_review.db_path(directory)
        checksum = file_sha256(database)
        result = rehearse(image_id, candidate_image_id, data_root=directory, expected_review=expected)
        if file_sha256(database) != checksum:
            raise RuntimeError("The read-only review ledger changed during rollout")
        result["review_ledger"] = {
            "source": "synthetic_sqlite_fixture",
            "verified_decision": "approved",
            "sqlite_sha256": checksum,
            "unchanged_after_rollback": True,
        }
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image-id", required=True, help="Known-good local image ID.")
    parser.add_argument("--candidate-image-id", help="Distinct local image that lacks the request metrics route.")
    parser.add_argument("--verify-review-ledger", action="store_true", help="Probe a shared synthetic SQLite review ledger.")
    args = parser.parse_args()
    try:
        if args.verify_review_ledger:
            result = rehearse_with_review_ledger(args.image_id, args.candidate_image_id)
        else:
            result = rehearse(args.image_id, args.candidate_image_id)
    except subprocess.CalledProcessError as exc:
        parser.exit(1, f"Docker {exc.cmd[1]} failed (exit {exc.returncode}).\n")
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"Rollback rehearsal failed: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
