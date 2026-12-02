# NEXUS OBSERVE v1.0.0 source release review

**Disposition: ready for a local synthetic demonstrator source release.** The repository owner retains the staging, commit and tagging decisions. This review targets the working-tree candidate on `main` above `078160761bb94992db60ca5885171a8be2ac12ad`. The initial index contained four tracked files, with README modified only in the working tree, plus 40 untracked candidate files. The review adds this report and the machine-readable source manifest. The index remained unstaged.

## Release boundary

The [46-file manifest](../release/v1.0.0-source.txt) is the complete source allowlist, including the review documents themselves. It covers project policies, runtime Python, configuration, static frontend assets, deployment, operator and lineage documentation, scripts, tests and the independent expected ledgers. Both historical SQLite files under `data/generated/` stay outside the release. Existing evidence remains on disk.

The disposable validation copy contains exactly the manifest entries, with byte-for-byte comparisons against the source files. It has no Git metadata, VOYAGE checkout, databases, private documents or generated state. Native test discovery starts from that copy with isolated Python imports. The tests generate their own temporary evidence.

## Evidence and provenance

| Check | Result and evidence boundary |
| --- | --- |
| Native Python | Full 37-test suite on 3.11.9 and 3.12.10 from the isolated allowlist. Includes the independent ledgers, approval isolation, unsuccessful verification, immutable baseline and API checks. |
| Docker Python | Supplied verified result of 37 passing tests on 3.11.18 in 1.691 seconds. The final review does not attach this result to an unrecorded image digest or claim a fresh Compose deployment. |
| Synthetic baseline | Six scenarios, 264 original observations, 12 detections and six incidents. Scenario F preserves two incidents at an identical timestamp. |
| Investigation and recovery | Seven bounded read-only tools, three approved synthetic sample actions, successful and unsuccessful verification, append-only SQLite evidence and independent replay. |
| UI | Eight executive sections. Prior native rendered Chrome acceptance exercised navigation, models, all six scenarios, action approval, verification, replay, scoped evidence retrieval and downloaded JSON. |
| Static checks | JavaScript syntax for both JS files and native PowerShell parser validation of the launcher. All 46 text files checked for trailing whitespace, conflict markers, missing final newlines and unnecessary blank lines at EOF. JSON and SVG parsed; browser asset and documentation links resolved within the copy. |
| DRIO lineage | Phase 1 9/19 (47.4%), Phase 2 11/33 (33.3%), current 11/43 (25.6%). Current scope has 4 exact, 7 adapted and 32 new top-level runtime definitions. The measure counts reviewed source lineage and provides no measured hours-saved figure. |

### Security and build-context review

The candidate-only scan checked private keys, provider tokens, access signatures, credential-bearing URLs and connection strings, authorization literals, assignments of credential values and high-entropy token candidates. The review reports only categories and filenames for findings. No embedded credential findings were confirmed. Pattern scanning provides bounded assurance and cannot establish the absence of every possible secret.

| Issue category | Filenames |
| --- | --- |
| Credential directory and database sidecar exclusion coverage, corrected | `.gitignore` |
| Broad Docker build context and nested exclusion coverage, corrected | `.dockerignore` |
| Embedded secret | None |

Git ignore checks exercised root and nested databases, journal/WAL/SHM files, generated output, credentials, private documents, caches and logs. Docker context admission is now a deny-all rule followed by exact file exceptions for the Docker control files and required runtime inputs. That policy was verified against the manifest and exclusion probes. No historical journal entered the scan, disposable copy or build allowlist.

### Deployment reproducibility

The Dockerfile copies three local trees and uses Python's standard library. Compose publishes only `127.0.0.1:8093`, sets a read-only root filesystem, drops capabilities and uses an independent named evidence volume. The launcher inspects the local base image and builds with `--pull=false --network=none`. Compose uses `--no-build --no-recreate --pull never`. The final review did not start, stop or restart containers.

The default Python base and application tags are mutable. For a binary release, retain the tested platform, immutable base repository digest, built image ID and corresponding test log. Supply the verified local digest via `-PythonImage`. An existing container may still use an earlier image under `--no-recreate`. The native launcher favors installed 3.11/3.12 and then falls back to PATH; use a named interpreter for reproducible release evidence. Browser automation additionally needs an existing browser, Node and Playwright. The application itself runs with Python and a browser.

Only `scripts/measure_reuse.py` needs Git and a separate reference repository to reproduce the independent lineage comparison. It reads `voyage360-v1.0.0` at `d3945b56b9b50757826ce9c9b0ace5e6c6874b4c`. Supply its location with `--reference`. The source runtime, normal tests, browser assets, container image and deployment launcher operate independently of that repository.

### Production and commercial boundaries

This is a single-operator, loopback demonstrator with a trusted local filesystem, synthetic telemetry and deterministic rules. Production deployment would require enterprise authentication and tenant segregation, durable cross-process authorization, independent audit protection and retention, integration contracts, load and availability testing, a recovery plan, calibrated detection and dependency/image scanning. This review covers the allowlisted source. It does not certify an operating-system image, a vendor integration, clinical operation or an autonomous remediation system.

Customer experience is illustrated through the diagnostic-delivery investigation. Revenue growth is illustrated through the editable account model. Reusable IP and additional business are illustrated through adapting measured DRIO components to adjacent services. Modeled economics and opportunities remain forecasts; verified engineering results are limited to prototype behavior and code lineage.

## Recommended Git commands

Run from the NEXUS repository root. The first two commands are read-only. The explicit staging block is prepared for the release owner and was not executed in this review.

```powershell
git status --short --branch --untracked-files=all
git diff --cached --name-only

$approved = @(
    '.dockerignore'
    '.gitattributes'
    '.gitignore'
    'Dockerfile'
    'README.md'
    'Start-NexusDemo.ps1'
    'compose.yaml'
    'config/investigation.json'
    'config/topology.json'
    'docs/architecture.md'
    'docs/drio-reuse-manifest.md'
    'docs/intelligent-operations.md'
    'docs/operator-guide.md'
    'docs/release-v1.0.0.md'
    'docs/scenario-catalog.md'
    'release/v1.0.0-source.txt'
    'scripts/browser-acceptance.cjs'
    'scripts/measure_reuse.py'
    'src/__init__.py'
    'src/console.py'
    'src/correlation/__init__.py'
    'src/correlation/pipeline.py'
    'src/demo.py'
    'src/drio/__init__.py'
    'src/drio/investigation.py'
    'src/drio/operational_events.py'
    'src/drio/topology.py'
    'src/economics.py'
    'src/investigation/__init__.py'
    'src/investigation/journal.py'
    'src/investigation/operations.py'
    'src/investigation/recovery.py'
    'src/investigation/tools.py'
    'src/operations.py'
    'src/telemetry/__init__.py'
    'src/telemetry/contract.py'
    'src/telemetry/fixtures.py'
    'tests/__init__.py'
    'tests/expected_ledgers.json'
    'tests/test_console.py'
    'tests/test_foundation.py'
    'tests/test_operations.py'
    'web/console.css'
    'web/console.js'
    'web/index.html'
    'web/system.svg'
)
$manifest = @(Get-Content -LiteralPath 'release/v1.0.0-source.txt')
if (($approved -join "`n") -cne ($manifest -join "`n")) { throw 'Manifest mismatch' }
git --literal-pathspecs add -- @approved
if ($LASTEXITCODE -ne 0) { throw 'Staging failed' }
git diff --cached --check
git diff --cached --name-status
```

Review the staged delta against the manifest before any subsequent release operation. Already-tracked files with identical contents naturally have no staged delta.
