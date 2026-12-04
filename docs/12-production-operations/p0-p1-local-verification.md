# DataNexus P0 and P1 local verification

Results recorded on December 4, 2026, UTC. The identity tests used loopback services and synthetic users and tenant records. The account restore test used a separate portal pointed at a recovered copy of the account database.

| Area | Verified result |
| --- | --- |
| Python suite | 271 tests passed against the combined checkout. |
| Local Keycloak and account recovery | 28 end-to-end checks passed. The recovered directory contained two test accounts and five audit entries. A session from before the restore was rejected by the recovered API, and fresh SSO opened the correct tenant's data. |
| USGS ingestion and export | The provider snapshot generated at 07:12:34 UTC contained 89 events. Interrupted publication preserved the previous snapshot, a retry completed the update, and incomplete input left the last successful export intact. |
| Power BI Desktop | The interactive report imported the 89-event reading and showed eight data domains and nine selectable reports on one page. |

Run `python -B -m unittest discover -s tests` for the Python suite. The [local identity configuration](p0-4-local-oidc.md) covers the managed account directory, audit journal, and recovery commands. The [Power BI setup](../../dashboards/powerbi/README.md) covers the two editable report projects and their local data imports.

Production approval and recovery targets require separate evidence from the target environment.
