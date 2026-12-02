# NEXUS OBSERVE

**v1.0.0 source release candidate** for an independent, local enterprise observability demonstrator. A synthetic diagnostic-delivery incident can be followed from a MELT observation through correlation, evidence retrieval, human approval and verification of a separate recovery sample.

## Run locally

From the repository root on Windows:

```powershell
powershell -ExecutionPolicy Bypass -File .\Start-NexusDemo.ps1
```

Open [the executive demonstrator](http://127.0.0.1:8093). The Python standard-library application runs offline. The eight application sections include an observability command center, incident simulation, investigation controls and illustrative business calculators. [Operator guide](docs/operator-guide.md)

## Validated engineering evidence

| Scope | Result |
| --- | --- |
| Complete suite | 37 tests on native Python 3.11 and 3.12. The supplied Docker validation records 37 passing tests on Python 3.11.18 in 1.691 seconds. |
| Six scenarios | 264 baseline synthetic observations, 12 detected symptoms and six correlated incidents. The simultaneous database and Workday alerts retained distinct incident identities. |
| Investigation and recovery | Seven bounded read-only tools and three allowlisted synthetic action types. Both successful and unsuccessful post-action verification were exercised. |
| Operator workflow | Native rendered-browser acceptance covered all eight sections, approval rejection, recovery, replay and downloaded evidence. The SQLite journal preserves original observations separately from post-action samples. |

## Strategic business pillars

- **Customer experience.** The diagnostic-delivery scenario lets a service owner trace a possible customer-facing delay back to observed evidence. Actual service improvement requires a customer baseline and outcome measurement.
- **Revenue growth.** The editable account model illustrates land, expand, cross-sell and retain opportunities. Qualification, pricing approval and contracting would establish a commercial outcome.
- **Reusable IP and additional business.** The DRIO event, correlation, investigation and recommendation interfaces can be adapted to another service workflow. Further engagements and delivery economics remain illustrative.

## Reuse and boundaries

The frozen source reference is VOYAGE 360 v1.0.0 at `d3945b5`. Reviewed lineage measured 9/19 definitions (47.4%) in Phase 1, 11/33 (33.3%) in Phase 2 and 11/43 (25.6%) in Phase 3. The current inventory contains 4 exact matches, 7 adaptations and 32 new definitions. These counts establish source lineage. Engineering hours saved would require a separate comparative study. Only the optional lineage measurement script reads the reference repository. [DRIO reuse manifest](docs/drio-reuse-manifest.md)

Operation is limited to synthetic data, deterministic investigation and isolated recovery samples. The case-study baseline and commercial forecasts are illustrative. Production integration, clinical use and authenticated enterprise execution are outside this release. [Source manifest](release/v1.0.0-source.txt) · [Release review and staging command](docs/release-v1.0.0.md)
