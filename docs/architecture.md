# NEXUS OBSERVE Phase 1

## Phase 2 extension

The Phase 1 architecture below remains the detection entry point. The separate `src.operations` CLI consumes its case ledgers and normalized MELT. It adds bounded read-only retrieval, a deterministic investigation policy, five local runbooks, an incident-specific approval gate and a three-action synthetic simulator. Verification uses the original detector on a new batch. The SQLite journal under `data/generated` preserves the baseline, decisions and post-action evidence. Enterprise identity, external collection and model integration remain proposals. [Phase 2 design and operating commands](intelligent-operations.md)

The local demonstrator answers an operator's question about a delayed diagnostic result. Which services emitted fault evidence, which business services depend on them, and which observations belong in a separate case? Every name, owner, measurement and request is synthetic.

## Repository audit and as-is architecture

At the start, NEXUS was a clean, independent Git working tree on `main` at `0781607`. The index contained four regular files. An inventory including hidden and ignored files found no other files outside Git metadata.

| Existing file | Finding |
| --- | --- |
| README.md | Project objectives, accelerator candidate, engineering principles and initialization release. |
| .gitignore | Excludes secrets, environment files, Python caches, generated data and evidence, local databases, frontend builds, private documents and IDE files. |
| .dockerignore | Similar exclusions, plus Git and GitHub metadata. No Dockerfile or image existed. |
| .gitattributes | `* text=auto` enables Git text normalization. |

The directory scaffold included `.github/workflows`, `config`, `data/generated`, `docs`, `evidence`, `scripts`, `tests`, `web` and `src/{adapters,correlation,drio,investigation,telemetry}`. There was no executable baseline, test suite, frontend, dependency manifest or configured remote. Local Git configuration used a non-bare working tree, case-insensitive paths, disabled symlinks, ref logging and LFS repository format 0. Read-only Git commands used per-command directory trust in the sandbox. Phase 1 adds files to this scaffold and retains the four original files.

## Implemented prototype

```text
Scenario A–F + fixed UTC clock + service inventory
    -> 4 fixture signals per service
    -> strict MELT validation and immutable DRIO evidence
    -> deduplicate by source reference and quarantine conflicts
    -> evaluate measurement thresholds and fault codes
    -> group detected symptoms by strong ID and anchored time window
    -> walk configured dependencies toward business consumers
    -> local JSON report with case ledgers and modeled impact
```

| Decision | Implementation and consequence |
| --- | --- |
| Offline, standard-library execution | `python -m src.demo` reads the local topology and prints JSON to stdout. The demo has no external runtime or repository dependency. |
| Separate platform and environment | Eleven services share the `synthetic-demo` deployment environment. Eight platform labels describe their simulated locations. A single request can cross platforms. |
| Preserve signal meaning | A metric carries name, unit and value. An event carries a named transition, a log carries a code, and a trace observation represents one span with status and duration. Resource keys, trace IDs and span IDs follow OpenTelemetry-inspired conventions. |
| Keep trace context explicit | A synthetic request traverses patient services, delivery, laboratory API, processing and database. Child spans resolve within the same trace. Logs and events reference spans. Metrics retain the request correlation ID. Other services use independent root spans. |
| Normalize evidence before detection | The frozen event carries source, source reference, provenance, UTC timestamp, service, platform, environment, signal type, kind, severity, correlation ID, trace/span/parent IDs and immutable signal attributes. A metric with INFO source severity can breach a numeric rule. |
| Make replay deterministic | Stable identity hashes source and reference. Equal normalized replays count once. Conflicting versions of one identity are excluded before detection and their references appear in the report. `accepted_count` counts unique accepted evidence. |
| Bound correlation | Within one environment and provenance, use correlation ID first, otherwise trace ID, otherwise a singleton. Sort by UTC time and event ID. Start a new case when a detection is more than ten minutes after the first detection in its bucket. Exactly ten minutes is inside the window. Different key types form separate groups. |
| Explain each case | Each ledger row identifies the service, UTC time, evidence reference, stable event ID and triggering rule. Numeric detections include value, unit and threshold. `--detail` supplies raw and canonical records for inspection. |
| Keep the graph configurable | `config/topology.json` lists synthetic service IDs, display names, platforms, owners and directed dependency lists. The graph affects impact analysis. Simulated request instrumentation is defined separately in the generator. |

### Reading service impact

An edge points from a consumer to its dependency. The main chain is `syn-patient → syn-delivery → syn-lab → syn-processor → syn-db`. The laboratory API also depends on the medical edge gateway, the gateway depends on the site network, and the database depends on the infrastructure host. SaaS workflows have no configured path to patient services.

Traversal follows explicit edges back to consumers and terminates on cycles. The report distinguishes services with detections from potentially affected consumers. In B, the operator sees a database metric and a slow-query log, the database owner, and a four-edge path to patient services. The case contains no observation of a patient-facing failure.

An empty dependency list means a modeled leaf. A missing list means the dependencies are unknown. An edge naming an unregistered target is reported as unresolved. An unknown observed service stays visible, including any explicitly modeled consumers. A null or absent owner remains unknown. The Jira fixture demonstrates missing ownership and dependency inventory.

### Business use

The result-delivery path gives a service owner a concrete customer-experience investigation to rehearse. Scenario F lets an account team demonstrate independent workforce and diagnostics workflows in the same estate. Extending the topology and evidence rules to another business workflow is a candidate expansion engagement. Service improvement, revenue and sales outcomes require measurement with a customer. The reusable engineering asset and its measured lineage are documented in [the DRIO manifest](drio-reuse-manifest.md).

## Proposed enterprise architecture and integration gaps

| Enterprise layer | Proposed responsibility | Phase 1 boundary |
| --- | --- | --- |
| Collection and tenancy | Authenticate collectors and vendor-specific read-only integrations, isolate tenants, sanitize attributes at collection. | Only in-process synthetic MELT. No OTLP receiver, native vendor protocol, credentials or live integrations. |
| Transport and storage | Buffer telemetry, impose backpressure, persist evidence with retention and residency controls, support replay across restarts. | One finite batch in memory. The time window bounds case membership. Batch volume is bounded by the fixtures. |
| Service catalogue | Reconcile inventory with service owners, version and verify edges, distinguish observations from proposed dependencies. | One local JSON graph. Missing knowledge is explicit. |
| Detection and SRE | Calibrate service-specific thresholds and SLOs, handle late arrivals and sampling, evaluate grouping quality and downstream impact. | Fixed rules and UTC fixture time. Identifiers are assumed trustworthy within their synthetic deployment scope. |
| Investigation and agent governance | Give an investigation agent scoped, read-only retrieval of case evidence. Require cited observations, uncertainty, operator review and recorded decisions. | Deterministic cases and evidence ledgers. No model calls, autonomous investigation, escalation or remediation. |
| Outcome measurement | Establish baseline result-delivery SLOs, triage time and case-review accuracy. Track adoption before attributing customer or commercial outcomes. | Six deterministic examples and independent expected results. |

## Security and privacy

The entry point accepts only scenario selection and output detail. Its inputs are checked-in code and trusted configuration. It creates no network listener, sends no requests and stores no observations on disk. Resource names and signal codes are controlled fixture values. The normalizer rejects unexpected fields, unsanctioned codes and incompatible contexts. Synthetic provenance is mandatory. The system handles no patient records, performs no medical-device control and has no production access. The validator is a fixture contract, not a de-identification service for external data.

## Run locally

From the NEXUS root in PowerShell with Python 3.11 registered in the Windows launcher:

```powershell
py -3.11 -B -m unittest discover -v
py -3.11 -B -m src.demo
py -3.11 -B -m src.demo --scenario F --detail
py -3.11 -B scripts/measure_reuse.py --reference ..\voyage360
```

Python 3.12 can run the same commands by substituting `-3.12`. Only the optional lineage measurement reads the sibling release via Git. All prototype and test execution is independent of VOYAGE.
