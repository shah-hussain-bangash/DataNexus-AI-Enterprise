# G4 Portal API read baseline

Run from the repository root with the portal API and test dependencies installed.

```powershell
python -m scripts.benchmark_portal_reads --workers 1 4 12 --requests-per-route 60
```

The benchmark runs the portal ASGI application in process and uses a temporary
SQLite fixture with 10,000 synthetic events across two tenants. It signs in once
with generated local credentials, warms up the three routes, then mixes health,
signed-in overview, and signed-in event-list requests at each worker count.
It checks session-scoped totals and tenant isolation in the event list.
An unexpected status or payload counts as a failure and produces a nonzero
exit code. The JSON records total throughput, per-route failure counts, and
nearest-rank p50 and p95 latencies for successful requests. Latency covers the
ASGI request and response body. JSON validation is included in throughput.
The report also includes the fixture database size and the timed window's
process CPU seconds and wall seconds for each worker count.

Use the same worker mix and machine when comparing local runs. This baseline
covers one ASGI process and SQLite. Production acceptance still requires a
deployed environment, representative data, network and database telemetry,
dashboard timing, and agreed load targets.
