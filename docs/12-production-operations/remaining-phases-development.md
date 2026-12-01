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

### Outstanding foundation work

The initial npm audit reports one critical and one high dependency finding in
the existing Next.js/PostCSS dependency tree. Framework remediation requires
a compatibility-tested upgrade; a passing build alone does not resolve these
advisories. The audit must remain blocking until remediated, without an ignore
or severity downgrade. Advisory counts can change as the registry is updated.

Enterprise identity, environment isolation, supply-chain hardening and security
review remain open. This increment does not close the entire foundation phase.

## Subsequent sequence

| Phase | Implementation focus | Evidence required before closing |
|---|---|---|
| Foundations | Framework remediation, identity boundaries, environment separation and CI security | Clean build and security checks, auth and cross-tenant negative tests, reviewed deployment decisions |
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

Local validation for this increment: **240 Python tests passed**, including
the optional Parquet tests with PyArrow 22.0.0; Python compilation, TypeScript
typecheck and the optimized portal build passed. CSS compatibility warnings
remain non-fatal. The dependency audit failed with the two findings described
above. GitHub Actions results must be checked independently after publication.

```powershell
python -m pip install pyarrow==22.0.0
python -m unittest discover -s tests -v
python -m compileall -q datanexus apps/api scripts
cd apps/web
npm ci --no-audit --no-fund
npm run lint
npm run build
npm audit --audit-level=high
```

The build uses no production credentials or provider calls. Browser acceptance,
live services, container runtime acceptance and cloud deployment are separate
checks and are not implied by these commands.
