# Remaining-phase development

Development started: 1 December 2026. The 72 capability requirements and the
76 verification tasks remain separate tracking views. Neither is evidence of
production completion.

## Active increment: engineering foundation

This increment adds a real portal build and typecheck to GitHub Actions,
alongside Python tests with PyArrow enabled. A committed npm lockfile and
`npm ci` make CI and portal container dependency installation repeatable.
The dependency audit is a separate blocking job, and its JSON report is retained
even when it fails. No check grants production approval.

Baseline verification found 13 Python test errors: eleven obsolete contracts
for the retired multi-page Power BI project and two malformed CSV fixtures.
Contracts now target the unified project's nine datasets and local snapshot
imports. CSV fixtures use actual newlines, allowing duplicate and round-trip
tests to exercise the importer. No importer acceptance rules were relaxed.

The historical portal consumers now use the reporting API's `distance_sum`
field. The Parquet integration test checks the exported value and both client
contracts, preventing the old `trip_distance_sum` expectation from returning.
The underlying Parquet column retains its original name.

### Framework security remediation

The initial audit found one critical and one high dependency finding in the
Next.js/PostCSS tree. The portal now pins Next.js **16.4.6**, React/React DOM
**19.3.1** and matching React type packages. The refreshed lockfile resolves
PostCSS **8.5.23**. The follow-up npm audit reports **zero known vulnerabilities**
across all severities as of 1 December 2026. This is a dependency-registry check,
not a penetration test or a production security certification. Keep the blocking
audit enabled; the registry can add new advisories later.

The upgrade follows the [official Next.js 16 migration guide](https://nextjs.org/docs/app/guides/upgrading/version-16).
The portal's catch-all API route awaits its route parameters. The landing-page
redirect uses the new `proxy.ts` convention, retaining the existing matcher and
server-side authentication boundary. Type checking first runs `next typegen`
so generated route declarations exist in a clean checkout. CI and the local
development Dockerfile use Node.js 24; `package.json` declares the same runtime.

Eight executable Node tests exercise the actual route handlers using the
installed Next.js request/response implementation. Only upstream fetch is
replaced with deterministic fixtures. They cover anonymous and unknown-route
denial, asynchronous nested routes, token forwarding, bounded event queries,
upstream rejection and cookie clearing, unavailable-service responses, the
landing redirect and foreign-origin sign-in denial. They use no live credentials.

The first Linux CI run exposed an existing file-order-dependent USGS tamper
test: its glob could select the manifest instead of the snapshot. The test
now selects the snapshot named by the manifest. The loader also explicitly
rejects non-object manifests and non-list snapshots, with negative tests for
both cases. This retains integrity checks while making invalid JSON shapes
fail with a controlled validation error on Windows and Linux.

### Outstanding foundation work

Enterprise identity, environment isolation, supply-chain hardening and security
review remain open. This increment does not close the entire foundation phase.

## Subsequent sequence

| Phase | Implementation focus | Evidence required before closing |
|---|---|---|
| Foundations | Identity boundaries, environment separation and CI security | Clean build and security checks, auth and cross-tenant negative tests, reviewed deployment decisions |
| Reliable data platform | Licensed collectors, durable replay, Bronze/Silver/Gold lineage, query APIs | Genuine source replay, duplicate/restart tests, integrity and reconciliation reports |
| Analytics and Power BI | Governed semantic model, refresh, RLS and secure embedding | DAX reconciliation, failed-refresh behavior, tenant isolation and authorized export tests |
| ML | Reproducible baselines, train/evaluate/serve and drift monitoring | Versioned datasets, held-out metrics, baseline comparison and drift exercise |
| GenAI and agents | Licensed retrieval, citations, constrained tools and human approval | Retrieval/citation evaluation, injection and tool-abuse tests, auditable approval workflow |
| Production operations | Observability, backups, recovery, load tests, staged deployment and rollback | Measured SLO/RTO/RPO, restore and rollback drills, independent release review |

Continue safe local development before provisioning external resources.
Cloud deployment depends on an authorized account, platform, domain, budget,
identity provider and operational owners. Source publication and Power BI
service integration depend on licensing and an authorized tenant. These inputs
must come from the project owner rather than be invented in code.

All 16 controls in the [production completion contract](production-completion-contract.md)
remain subject to independent evidence and review. Keep the release gate closed
until its real acceptance conditions are satisfied.

## Reproduce the checks

Local validation for the upgraded increment: **242 Python tests and eight Node
route tests passed**, including the optional Parquet tests with PyArrow 22.0.0.
TypeScript typecheck and the optimized Next.js 16 portal build passed. The npm
audit passed with zero findings. The initial increment also passed Python
compilation. GitHub Actions results must be checked independently after publication.

A temporary production-build server on localhost port 13010 was used for browser
checks: the workspaces overview and sign-in rendered, and selecting All
Capabilities followed by Power BI displayed its eight capability entries.
This was a frontend compatibility check. The existing service on port 13000
was not replaced, and authenticated backend/provider integration was not
claimed by this check.

```powershell
python -m pip install pyarrow==22.0.0
python -m unittest discover -s tests -v
python -m compileall -q datanexus apps/api scripts
cd apps/web
# Use Node.js 24, matching CI and the portal Dockerfile.
npm ci --no-audit --no-fund
npm run lint
npm run test:routes
npm run build
npm audit --audit-level=high
```

The build uses no production credentials or provider calls. Full browser
acceptance, live services, container runtime acceptance and cloud deployment
are separate checks and are not implied by these commands.
