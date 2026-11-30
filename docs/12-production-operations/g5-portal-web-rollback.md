# G5 Portal web entry point rollback rehearsal

Use a local Docker engine and the Portal API Python dependencies. Build the
current Portal web and API images with their Dockerfiles. Build a candidate API
from a revision with session authentication and without the MTA review
request API. Capture each immutable image ID with `docker build --iidfile`.

```powershell
python -m scripts.rehearse_portal_web_rollback --web-image-id $web --api-image-id $knownGood --candidate-api-image-id $regressionCandidate
```

If Docker's default address pools are full, pass an unused private subnet
with `--subnet`. The runner leaves existing Docker networks intact.

The drill keeps one Next.js container on a fixed loopback port and swaps the
API behind it on a private Docker network. It signs in through Next.js with
the configured origin and retains one HTTP cookie session across all phases.
The browser-facing review route must return the same synthetic approval before
and after rollback. The candidate must return HTTP 404 for the review while
session identity continues to work.

The backend has no published host port. The drill uses a read-only temporary
ledger and removes the containers and network it creates. Production HTTPS
ingress, deployed storage, and operational sign-off remain separate checks.
