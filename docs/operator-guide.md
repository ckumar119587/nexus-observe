# NEXUS OBSERVE executive demonstrator

Start with Business Challenge to review the supplied case baseline, then use Live Incident Simulation to create an execution. Command Center and Agentic Operations use the selected run. The value calculators use independent illustrative assumptions.

## Native startup

From PowerShell on this machine:

```powershell
Set-Location 'E:\Projects\Factspan-Case-Studies\nexus-observe'
powershell -ExecutionPolicy Bypass -File .\Start-NexusDemo.ps1
```

Open [the local application](http://127.0.0.1:8093). The launcher selects a locally registered Python 3.11 or 3.12 first. The direct equivalent on this machine is `py -3.12 -B -m src.console`. Ctrl+C stops the native process and leaves its SQLite evidence available across starts. If port 8093 is occupied, check the existing listener. A native operator can choose another loopback port with `py -3.12 -B -m src.console --port 8094`.

## Offline Docker startup

Use Docker mode on a host with a functioning local Docker engine, Compose, and a pre-existing Linux Python 3.11 runtime image. The script inspects the supplied base image before building. Build steps use no network, the application has no package dependencies, and Compose uses a local image with pull policy `never`.

```powershell
docker image ls
.\Start-NexusDemo.ps1 -Mode Docker -PythonImage python:3.11-slim
```

Supply the actual locally available tag with `-PythonImage`. The wrapper performs the equivalent of the following commands, proceeding only if each preceding command succeeds:

```powershell
docker image inspect python:3.11-slim
docker build --pull=false --network=none --build-arg PYTHON_IMAGE=python:3.11-slim -t nexus-observe:phase3 .
docker compose up -d --no-build --no-recreate --pull never
```

The Compose project is `nexus-observe`. Its only publication is `127.0.0.1:8093:8093`. Source and configuration reside on a read-only root filesystem. The non-root process writes the dedicated named volume `nexus-observe-phase3-evidence`. The native equivalent is `data/generated/console.sqlite3`. The Phase 2 CLI continues to use `data/generated/operations.sqlite3`. VOYAGE volumes, networks and containers are independent. The supplied release validation records 37 tests on Docker Python 3.11.18 in 1.691 seconds. The final source review used a disposable copy for the native suite. The Docker test result establishes interpreter compatibility in a container. End-to-end Compose startup and named-volume behavior were reviewed statically in this pass.

## Navigation

| Section link | Operator task |
| --- | --- |
| [Business Challenge](http://127.0.0.1:8093/#challenge) | Review the original annual costs, incident rate, restoration time and eight environments. |
| [Business Value & Growth Strategy](http://127.0.0.1:8093/#value) | Edit assumptions and select Recalculate models to update customer economics and the separate account opportunity. |
| [Architecture Transformation](http://127.0.0.1:8093/#architecture) | Switch among as-is, proposed enterprise and implemented local SVG views. |
| [Enterprise Observability Command Center](http://127.0.0.1:8093/#command) | Load a recorded run, filter incident and evidence tables, inspect the configured topology and review measured KPIs. |
| [Live Incident Simulation](http://127.0.0.1:8093/#simulation) | Execute any of the six actual fixtures and inspect the original detection ledger. |
| [Intelligent & Agentic Operations](http://127.0.0.1:8093/#operations) | Select an incident, execute its investigation, review evidence, record a decision, generate a sample and verify it. |
| [DRIO Reusable Accelerator](http://127.0.0.1:8093/#drio) | Compare measured code lineage at three declared scopes and review reusable components. |
| [MVP & Commercial Proposal](http://127.0.0.1:8093/#proposal) | Review weekly acceptance, staffing, pricing, responsibilities, risks, exclusions and expansion. |

## Guided demonstration

1. Execute B, Database latency. Inspect the two ledger entries and open Agentic Operations.
2. Select **Investigate**. Review the slow-query log, 840 ms measurement, suspected cause, missing evidence, database owner and DB-01 recommendation. **Retrieve scoped evidence** resolves the readings referenced by the seven-tool investigation. The dependency graph identifies possible consumers.
3. Select **Attempt without approval**. Read the rejection in the audit. **Reject action** records an operator refusal and keeps the decision pending.
4. Select **Grant synthetic approval**, choose the healthy sample, and **Execute approved simulation**. The incident now has a separate sample and is in SIMULATED_RECOVERY. **Verify post-action batch** invokes the existing detector and yields VERIFIED with four new observations and zero detections.
5. Start a fresh B run, approve it, choose **Persistent failure**, execute and verify. The two remaining detections yield UNRESOLVED. The original 44 observations remain available in both runs. Use **Replay journal** to reload persisted state and **Download synthetic evidence** to export the generated records as JSON.
6. Execute F. Both ledger timestamps match exactly. The database and Workday observations carry different request IDs and produce two incidents. Investigate each separately. Both receive REVIEW-01. The configured downstream patient-service path appears only for the database incident.

The command-center duration is the sum of the journal's measured local execution intervals in milliseconds. Wall-clock audit timestamps are separate and include operator pauses. A trace KPI counts recorded spans. Unknown dependency inventory, a modeled leaf, direct detection, possible upstream impact and post-action verification have separate representations.

## Calculator conventions

Annual downtime reduction equals annual downtime impact times the fractional MTTR reduction. Incident volume also determines annual hours avoided at the assumed restoration-time improvement. Tool savings equal tool spend times the reduction percentage. Gross economic benefit adds downtime reduction and tool savings. Net benefit subtracts incremental annual operating cost. Engineering capacity release is reported separately.

Simple payback in months equals investment divided by positive annual net benefit times twelve. NPV discounts each year-end steady-state net benefit and subtracts the initial expanded deployment investment. At the supplied defaults, net benefit is $1,450,000, NPV is $3,255,935.39 and payback is 2.90 months. Overlap, variable business value per hour and ramp-up can materially alter the result. Commercial opportunity counts one year of retain alongside the land, expand and cross-sell amounts. The default opportunity is $1,425,700, including $240,000 recurring. At 30% blended margin, estimated delivery cost is $997,990 and gross profit is $427,710.

The eight-week, 1,920-hour MVP costs $130,000 including reserve. Cost divided by 0.70 gives an indicative price of $185,714.29. The opportunity calculator uses the supplied rounded $185,700 land assumption. The later $350,000 expanded deployment investment belongs to the customer model.

## Local API and trust boundary

### v1.0.0 release evidence and operating limits

The six scenario baselines total 264 synthetic observations, 12 detected symptoms and six incidents. The seven bounded investigation tools and three allowlisted sample actions are exercised through the backend. Both verification outcomes, original-evidence retention, SQLite replay and sanitized download are part of the tested operator workflow. The 37-test native suite passes on Python 3.11 and 3.12. Native rendered-browser acceptance covers eight executive sections.

For repeatable container builds, record the locally available base image's immutable repository digest, platform, image ID and application image ID alongside the test results. Pass that verified local base reference through `-PythonImage`. The defaults `python:3.11-slim` and `nexus-observe:phase3` are movable tags. With `--no-recreate`, an existing container can keep using an older image. Inspect the image ID before attributing a result to a build. The native launcher can fall back to another installed Python, so record `sys.version` or select the validated interpreter explicitly for release checks.

Local-file trust, shared run history and a single-process mutation lock define this deployment boundary. Production would require enterprise identity and authorization, cross-worker coordination, protected audit retention and restore tests, calibrated detection, vendor integration testing and independent security and performance validation. The customer-experience workflow is a demonstration, the revenue-growth figures are forecasts, and measured reusable IP supports potential additional business. The release evidence establishes neither customer outcomes nor engineering-effort savings. [Release review](release-v1.0.0.md)

The HTTP layer serves an explicit asset and route allowlist. A session cookie is HTTP-only and SameSite Strict. Mutations require the exact permitted Host and Origin, the session CSRF token, JSON-object field validation and a bounded body of at most 4 KiB. A single nonblocking process lock admits one state change at a time. A monotonically increasing per-session request sequence rejects a replay, including duplicated scenario creation. The UI refreshes its session state after an error. Sessions expire after one hour of inactivity. The localhost process is intended for one trusted operator, with a shared local evidence history. It does not authenticate enterprise identities.

| Endpoint | Behavior |
| --- | --- |
| GET /api/session | Obtain session, available scenarios and model defaults. |
| GET /api/runs | List the latest 40 browser executions. Earlier runs remain addressable by ID. |
| GET /api/runs/{id} | Replay selected synthetic evidence, audit, topology, KPIs and incidents. |
| GET /api/runs/{id}/incidents/{incident}/evidence | Resolve the MELT references returned by the recorded investigation tools. |
| GET /api/runs/{id}/download | Download the projected synthetic report. Raw fixture envelopes, policy snapshots, quarantine and session secrets are excluded. |
| POST /api/run, /api/investigate | Generate, normalize and correlate telemetry, then investigate a named incident in its run. |
| POST /api/approve, /api/decline, /api/simulate, /api/verify | Invoke the Phase 2 decision boundary and append lifecycle outcomes. Only three fixed data-only sample actions are supported. |
| POST /api/calculate | Evaluate the supplied numerical assumptions without persisting them. |

Browser investigation pauses after correlation, and browser simulation pauses before verification. The existing CLI still runs its earlier combined stages. The original detector evaluates the post-action batch. The journal preserves all previous state transitions and the original observations. No live vendor ingestion, device control, production remediation or external model is involved. Enterprise architecture and LLM controls are proposals. [Investigation design](intelligent-operations.md)

## Validation commands

```powershell
py -3.12 -B -m unittest discover -v
node --check web/console.js
node --check scripts/browser-acceptance.cjs
py -3.12 -B scripts/measure_reuse.py --scope phase1
py -3.12 -B scripts/measure_reuse.py --scope phase2
py -3.12 -B scripts/measure_reuse.py --scope current

$py311 = (Get-ChildItem "$env:TEMP\nexus-py311-*\runtime\python.exe" | Select-Object -First 1).FullName
& $py311 -B -c "import os,runpy,sys; sys.path.insert(0,os.getcwd()); runpy.run_module('unittest',run_name='__main__')" discover
```

For a real browser pass, start the native server in a separate terminal. The optional harness uses an existing local Chrome and Playwright installation. It creates demonstration runs in the browser evidence store. On the validation machine:

```powershell
$env:NEXUS_PLAYWRIGHT = 'C:\Users\CK\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules\playwright'
node scripts/browser-acceptance.cjs
```

### Browser acceptance checklist

| Check | Verified result |
| --- | --- |
| Eight stable hash routes, three architecture selectors | All eight views rendered. Each architecture selection displayed its corresponding SVG. |
| Browser A–F | Each emitted 44 observations. Detection counts were 0, 2, 2, 2, 4, 2. Incident counts were 0, 1, 1, 1, 1, 2. |
| Investigation, scope and isolation | All detected cases investigated. Scoped MELT loaded. F showed the same timestamp and distinct request IDs. |
| Governance | Unapproved simulation rejected. Decline and approval recorded. Approved execution paused at SIMULATED_RECOVERY until verification. |
| Verification and replay | B, C and D healthy samples reached VERIFIED. Persistent B reached UNRESOLVED with two detections. Replayed data retained 44 original observations and four separate post-action records. |
| Download | Chrome saved a run-specific JSON attachment. Parsed evidence matched the selected run and outcome. |
| Interaction and layout | Search and signal/state filters worked. Default NPV and edited commercial results rendered. Service graph displayed. The 390 px challenge view fit without horizontal page overflow. |
| Automated suite | 31 preserved tests plus 6 new HTTP acceptance tests passed on Python 3.11.9 and 3.12.10. JavaScript syntax checked with Node. |

## Phase 3 changed-file manifest

| Change | Files |
| --- | --- |
| Added HTTP application and financial models | `src/console.py`, `src/economics.py` |
| Extended existing operations with optional staged investigation and verification | `src/investigation/operations.py` |
| Added browser UI and vector artwork | `web/index.html`, `web/console.css`, `web/console.js`, `web/system.svg` |
| Added local deployment assets | `Dockerfile`, `compose.yaml`, `Start-NexusDemo.ps1` |
| Added verification and extended historical scope selection | `tests/test_console.py`, `scripts/browser-acceptance.cjs`, `scripts/measure_reuse.py` |
| Added or updated documentation | `docs/operator-guide.md`, `docs/drio-reuse-manifest.md`, `README.md` |
| Generated locally under existing exclusions | `data/generated/console.sqlite3` |

The new Python runtime inventory is 4 exact, 7 adapted and 32 new definitions, totaling 43. This definition-count metric excludes UI assets and delivery effort. [Measurement method and source mapping](drio-reuse-manifest.md)
