# G5 Portal API image rollback rehearsal

Build the Portal API from two isolated checkouts using the same Docker engine.
Use a known-good revision with G4 request monitoring and a second revision
from before that feature. Capture the immutable local image ID in each checkout.

```powershell
docker build --iidfile api-image.iid --file apps/api/Dockerfile .
```

From the checkout containing this drill, pass both IDs to the runner.

```powershell
python -m scripts.rehearse_portal_config_rollback --image-id $knownGood --candidate-image-id $regressionCandidate
```

The candidate uses an older revision to simulate a release that lost a
required API capability. All three runs use the same synthetic sign-in
configuration and loopback port. The runner verifies health, sign-in, session
identity, and the administrator request metrics endpoint. The candidate must
pass sign-in and return HTTP 404 for metrics. The restored image must pass
every check.

The result records both image IDs and the time from rejecting the candidate
to verifying the restored image. Each container is removed after its probe.
Production release verification still requires staged ingress, persistent
data and migration compatibility, and operational sign-off.
