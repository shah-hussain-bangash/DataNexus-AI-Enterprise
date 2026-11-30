"""Measure local DataNexus API reads against an isolated synthetic database."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import importlib
import json
import math
import os
from pathlib import Path
import secrets
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
from unittest.mock import patch

from fastapi.testclient import TestClient


TENANT = "benchmark"
EVENTS_PER_TENANT = 5_000
ROUTES = ("/health", "/api/v1/overview", "/api/v1/events?limit=100")


def seed(path):
    with closing(sqlite3.connect(path)) as connection:
        connection.execute(
            """CREATE TABLE events (
                event_id TEXT PRIMARY KEY, source_time TEXT, tenant_id TEXT,
                icao24 TEXT, latitude REAL, longitude REAL, raw_json TEXT
            )"""
        )
        connection.execute(
            "CREATE INDEX event_tenant_time ON events (tenant_id, source_time DESC, event_id DESC)"
        )
        connection.executemany(
            "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                (f"{tenant}-{index:05}", "2026-01-01T00:00:00Z", tenant,
                 f"{index:06x}", 40.7, -73.9, '{"source":"benchmark"}')
                for tenant in (TENANT, "other")
                for index in range(EVENTS_PER_TENANT)
            ),
        )
        connection.commit()


@contextmanager
def fixture_client(root):
    api = Path(__file__).resolve().parents[1] / "apps" / "api"
    with patch.object(sys, "path", [str(api), *sys.path]):
        auth = importlib.import_module("auth")
        portal = importlib.import_module("main")
    database = root / "aviation.sqlite3"
    seed(database)
    password = secrets.token_hex(24)
    settings = {
        "DATANEXUS_SESSION_SECRET": secrets.token_hex(48),
        "DATANEXUS_ADMIN_USERNAME": "benchmark_operator",
        "DATANEXUS_ADMIN_TENANT": TENANT,
        "DATANEXUS_ADMIN_PASSWORD_HASH": auth.hash_password(password),
        "DATANEXUS_AUDIT_REQUIRED": "false",
    }
    with patch.dict(os.environ, settings), patch.object(portal, "DB_PATH", str(database)):
        with TestClient(portal.app, raise_server_exceptions=False) as client:
            login = client.post("/auth/login", json={"username": "benchmark_operator", "password": password})
            login.raise_for_status()
            client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
            yield client


def valid_response(route, body):
    if route == ROUTES[0]:
        return body["status"] == "ok"
    if route == ROUTES[1]:
        return (body["workspace"]["tenant_id"] == TENANT
                and body["events"]["total_events"] == EVENTS_PER_TENANT
                and body["events"]["sample_size"] == 500)
    return (body["configured"] is True and body["total"] == EVENTS_PER_TENANT
            and len(body["events"]) == 100
            and all(event["tenant_id"] == TENANT for event in body["events"]))


def measure(client, route):
    started = perf_counter()
    response = client.get(route)
    elapsed_ms = (perf_counter() - started) * 1000
    if response.status_code != 200:
        return elapsed_ms, f"http_{response.status_code}"
    try:
        valid = valid_response(route, response.json())
    except (KeyError, TypeError, ValueError):
        valid = False
    return elapsed_ms, None if valid else "response_validation_failed"


def percentile(samples, fraction):
    return round(samples[math.ceil(fraction * len(samples)) - 1], 3)


def run_case(client, workers, requests_per_route):
    routes = ROUTES * requests_per_route
    with ThreadPoolExecutor(max_workers=workers) as pool:
        started = perf_counter()
        cpu_started = process_time()
        measurements = list(pool.map(lambda route: measure(client, route), routes))
        cpu_seconds = process_time() - cpu_started
        elapsed = perf_counter() - started
    results = {}
    for index, route in enumerate(ROUTES):
        matched = measurements[index::len(ROUTES)]
        successful = sorted(ms for ms, error in matched if error is None)
        errors = sorted({error for _, error in matched if error is not None})
        results[route] = {
            "requests": len(matched),
            "failures": len(matched) - len(successful),
            "error_types": errors,
            "p50_ms": percentile(successful, 0.5) if successful else None,
            "p95_ms": percentile(successful, 0.95) if successful else None,
        }
    return {
        "workers": workers,
        "requests_per_second": round(len(routes) / elapsed, 2),
        "wall_seconds": round(elapsed, 6),
        "process_cpu_seconds": round(cpu_seconds, 6),
        "routes": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", nargs="+", type=int, default=[1, 4, 12])
    parser.add_argument("--requests-per-route", type=int, default=60)
    args = parser.parse_args()
    if len(args.workers) > 10 or any(not 1 <= value <= 32 for value in args.workers):
        parser.error("Choose up to 10 worker counts between 1 and 32.")
    if not 1 <= args.requests_per_route <= 1000:
        parser.error("Choose between 1 and 1000 requests per route.")
    with TemporaryDirectory(prefix="datanexus-portal-benchmark-") as temp:
        root = Path(temp)
        with fixture_client(root) as client:
            if any(measure(client, route)[1] for route in ROUTES):
                raise SystemExit("Benchmark warm-up failed response validation.")
            cases = [run_case(client, workers, args.requests_per_route) for workers in args.workers]
            fixture_database_bytes = (root / "aviation.sqlite3").stat().st_size
    failures = sum(route["failures"] for case in cases for route in case["routes"].values())
    print(json.dumps({
        "scope": "in_process_asgi_synthetic_sqlite",
        "seed_events": 2 * EVENTS_PER_TENANT,
        "fixture_database_bytes": fixture_database_bytes,
        "total_requests": len(cases) * len(ROUTES) * args.requests_per_route,
        "failures": failures,
        "cases": cases,
    }, indent=2))
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
