# G4 Portal API request monitoring

A signed-in local administrator can retrieve a JSON snapshot from
`GET /api/v1/operations/request-metrics` using their bearer session token.
The API uses the existing readiness permission. The response is marked
`Cache-Control: no-store`.

The snapshot records total requests, HTTP status classes, and latency buckets
per route template. All unmatched URLs use the same label. It contains no
concrete path parameters, query strings, identities, tokens, or payloads.
The metrics endpoint is excluded from its own counters.

Latency runs from request entry until the ASGI application returns. Each count
belongs to one bucket using the listed inclusive upper bounds in milliseconds.
The final bucket covers latency above the largest bound. Use the change between
two snapshots taken from the same process to measure recent activity. The
process instance ID and snapshot sequence identify comparable, ordered reads.

Save two authenticated snapshots from the same application instance and run
the alert check from the repository root:

```powershell
python -m scripts.check_portal_request_alerts before.json after.json --min-requests 20 --error-percent 5 --slow-percent 20 --slow-over-ms 250
```

The values above are drill settings. Set thresholds for your deployment after
reviewing its baseline. The checker compares request deltas per route and
reports HTTP 5xx and requests strictly above the selected latency bucket.
It returns 0 when no route reaches a threshold, 3 when at least one route
alerts, and 2 for invalid input. Routes below the minimum sample size are
reported as insufficient traffic. After a restart, capture a new pair.

The snapshot covers one API process and resets on restart. Central collection,
scheduled checks, alert delivery, retention, broker lag, data freshness, cost, and Power BI
performance still require separate signals and deployment verification.
