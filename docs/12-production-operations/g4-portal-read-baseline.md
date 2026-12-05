# G4 Portal API read baseline

Run from the repository root with the portal API dependencies and `httpx` installed.

```powershell
python -m scripts.benchmark_portal_reads --workers 1 4 12 --requests-per-route 60
```

The benchmark runs the portal ASGI application in process and uses a temporary
SQLite fixture with 10,000 synthetic events across two tenants. It stores its
sessions in the same temporary directory and uses local password sign-in with
the external identity provider and audit database disabled for the run. It signs in once
with generated local credentials, warms up the three routes, then mixes health,
signed-in overview, and signed-in event-list requests at each worker count.
It checks session-scoped totals and tenant isolation in the event list.
An unexpected status or payload counts as a failure and produces a nonzero
exit code. The JSON records total throughput, per-route failure counts, and
nearest-rank p50 and p95 latencies for successful requests. Latency covers the
ASGI request and response body. JSON validation is included in throughput.

Use the same worker mix and machine when comparing local runs. This baseline
covers one ASGI process and SQLite. Production acceptance still requires a
deployed environment, representative data, network and database telemetry,
dashboard timing, and agreed load targets.

## Local baseline recorded December 5, 2026

Windows, Python 3.14.8, main revision `4d6b4a0` plus this benchmark.
The command above completed 540 measured requests with zero status or payload
validation failures.

| Workers | Requests/s | Health p95 (ms) | Overview p95 (ms) | Events p95 (ms) |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 274.17 | 1.877 | 5.363 | 5.032 |
| 4 | 229.83 | 5.441 | 48.386 | 19.315 |
| 12 | 146.71 | 11.354 | 252.444 | 65.173 |

Overview had the highest p95 at 12 workers. Additional profiling is needed to
identify what accounts for the increase.
