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
two snapshots taken from the same process to measure recent activity.

The snapshot covers one API process and resets on restart. Central collection,
alert delivery, retention, broker lag, data freshness, cost, and Power BI
performance still require separate signals and deployment verification.
