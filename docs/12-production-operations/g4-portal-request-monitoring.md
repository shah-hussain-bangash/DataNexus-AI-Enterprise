# G4 Portal API request monitoring

An administrator in the configured local workspace can retrieve a JSON snapshot from
`GET /api/v1/operations/request-metrics` using their bearer session token.
The workspace is set by `DATANEXUS_ADMIN_TENANT` (default: `demo`). The response is marked
`Cache-Control: no-store`.

The snapshot records total requests, HTTP status classes, and latency buckets
per route template. All unmatched URLs use the same label. It contains no
concrete path parameters, query strings, identities, tokens, or payloads.
The metrics endpoint is excluded from its own counters.

Latency runs from request entry until the ASGI application returns. Each count
belongs to one bucket using the listed inclusive upper bounds in milliseconds.
The final bucket covers latency above the largest bound. Use the change between
two snapshots taken from the same process to measure recent activity.

The snapshot covers one API process and resets on restart. Central collection,
alert delivery, retention, broker lag, data freshness, cost, and Power BI
performance still require separate signals and deployment verification.

Run the integration tests from the repository root with the Portal API and
`httpx` dependencies installed:

```powershell
python -m unittest discover -s tests -p test_portal_request_metrics.py -v
```
