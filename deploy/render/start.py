"""Run a read-only synthetic DataNexus demo as one web service."""

from contextlib import closing
import hashlib
from http.client import HTTPConnection
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "api"))
from auth import hash_password


def seed(database):
    with closing(sqlite3.connect(database)) as db:
        db.execute(
            "CREATE TABLE events (event_id TEXT PRIMARY KEY, source_time TEXT, "
            "tenant_id TEXT, icao24 TEXT, latitude REAL, longitude REAL, raw_json TEXT)"
        )
        db.executemany(
            "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                ("demo-1", "2026-01-01T12:00:00Z", "render-demo", "aaa001", 25.2, 55.3,
                 '{"source":"synthetic render demo","payload":{"callsign":"DEMO1"}}'),
                ("demo-2", "2026-01-01T12:05:00Z", "render-demo", "aaa002", 25.4, 55.1,
                 '{"source":"synthetic render demo","payload":{"callsign":"DEMO2"}}'),
                ("other-1", "2026-01-01T12:10:00Z", "synthetic-other", "aaa003", 0, 0,
                 '{"source":"synthetic tenant boundary"}'),
            ],
        )
        db.commit()


def wait_for_api(api):
    for _ in range(60):
        if api.poll() is not None:
            break
        connection = HTTPConnection("127.0.0.1", 8000, timeout=1)
        try:
            connection.request("GET", "/health")
            if connection.getresponse().status == 200:
                return
        except OSError:
            pass
        finally:
            connection.close()
        time.sleep(1)
    raise SystemExit("The demo API did not become ready.")


def stop(processes):
    for process in reversed(processes):
        if process.poll() is None:
            process.terminate()
    for process in processes:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def main():
    password = os.environ.pop("DATANEXUS_DEMO_PASSWORD", "")
    secret = os.environ.pop("DATANEXUS_SESSION_SECRET", "")
    origin = os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("DATANEXUS_PUBLIC_ORIGIN")
    if len(password) < 12 or len(secret) < 32 or not origin:
        raise SystemExit("Set a demo password, a signing secret, and the service origin.")

    def shutdown(*_):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    processes = []
    with TemporaryDirectory(prefix="datanexus-demo-") as directory:
        database = Path(directory) / "aviation.sqlite3"
        seed(database)
        api_env = dict(
            os.environ, DATANEXUS_ADMIN_USERNAME="demo-admin", DATANEXUS_ADMIN_TENANT="render-demo",
            DATANEXUS_ADMIN_PASSWORD_HASH=hash_password(password),
            # This published passphrase is limited to the synthetic demo visitor.
            DATANEXUS_DEMO_VIEWER_PASSWORD_HASH=hash_password("DataNexus-Preview-2026"),
            DATANEXUS_SESSION_SECRET=hashlib.sha256(secret.encode()).hexdigest(),
            DATANEXUS_DATA_ROOT=directory, DATANEXUS_SQLITE_PATH=str(database),
            DATANEXUS_AUDIT_REQUIRED="false",
        )
        web_env = dict(os.environ, API_INTERNAL_URL="http://127.0.0.1:8000",
                       DATANEXUS_PUBLIC_ORIGIN=origin, HOSTNAME="0.0.0.0")
        try:
            api = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000"],
                cwd=ROOT / "api", env=api_env,
            )
            processes.append(api)
            wait_for_api(api)
            processes.append(subprocess.Popen(["node", "server.js"], cwd=ROOT / "web", env=web_env))
            while all(process.poll() is None for process in processes):
                time.sleep(1)
            raise SystemExit("A demo service stopped unexpectedly.")
        finally:
            stop(processes)


if __name__ == "__main__":
    main()
