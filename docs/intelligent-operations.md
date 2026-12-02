# Investigating a synthetic incident

A database case starts with two observations from the same request. The database reports 840 ms against an inclusive 500 ms threshold, and its application log reports a slow query. Phase 2 retrieves the underlying records, follows the request spans, identifies the configured database owner, and proposes a sample-generation runbook. The cause stays **suspected**, including after a successful simulation.

## Demonstrate, inspect and replay

Run from the NEXUS root in PowerShell. The combined demonstration requires an explicit action argument and exactly one incident. It attempts simulation before approval, records the rejection, applies the named synthetic decision to the newly created run and incident, and verifies fresh evidence.

```powershell
$demo = py -3.12 -B -m src.operations run B --approve-synthetic sample-db | ConvertFrom-Json
$demo.incidents[0].trace | Format-Table operation,state,outcome
$record = py -3.12 -B -m src.operations replay $demo.run_id | ConvertFrom-Json
$record.audit | Where-Object operation -eq 'assess' | ForEach-Object { $_.detail.investigation | ConvertTo-Json -Depth 12 }
$record.audit[-1].detail.verification | ConvertTo-Json -Depth 12
py -3.12 -B -m src.operations run B --approve-synthetic sample-db --outcome persist
py -3.12 -B -m src.operations run C --approve-synthetic sample-lab
py -3.12 -B -m src.operations run D --approve-synthetic sample-edge
py -3.12 -B -m src.operations run E
py -3.12 -B -m src.operations run F
```

For separate operator decisions across processes, start with a fresh incident. The first simulation command below deliberately returns exit code 2 and records the rejection. Approval alone leaves the incident in APPROVED.

```powershell
$r = py -3.12 -B -m src.operations run B | ConvertFrom-Json
$id = $r.incidents[0].incident
py -3.12 -B -m src.operations simulate $r.run_id $id sample-db
py -3.12 -B -m src.operations approve $r.run_id $id sample-db
py -3.12 -B -m src.operations simulate $r.run_id $id sample-db
py -3.12 -B -m src.operations replay $r.run_id
```

Use `decline` in place of `approve` to record a refusal and leave a case awaiting an explicit decision. Replay opens the existing database read-only and returns the stored snapshot and audit rows in sequence order. It can inspect an earlier run after the source configuration changes.

## Lifecycle and authority

| Stage | Evidence or decision required | Next permitted operation |
| --- | --- | --- |
| DETECTED → CORRELATED | Phase 1 threshold or fault-code detections and strong grouping basis | Scope the investigation |
| INVESTIGATING | Invoke metrics, events, logs, traces, dependencies, ownership and runbooks in fixed order | Assess the retrieved observations |
| RECOMMENDED | Record directly observed symptoms, cited hypothesis, modeled impact, conflicts, gaps, owner and selected runbook | Request approval for an allowlisted action, or hand off for owner review |
| APPROVAL_REQUIRED | An operator names the run, incident and proposed action | Approve or decline |
| APPROVED | The persisted decision matches that run, incident, action and isolated simulation domain | Generate a separate post-action sample once |
| SIMULATED_RECOVERY → VERIFYING | Four new observations carry separate evidence references and a new request context | Evaluate using Phase 1 normalization, deduplication and detection |
| VERIFIED / UNRESOLVED | Complete four-signal coverage with zero remaining detections passes. A remaining detection, missing coverage or conflicting reference fails. | Finish the demonstration or refer the unresolved outcome to the owner |

The original DRIO recommendation guard limits the investigation to recommendations. The separate action dispatcher recognizes only `sample-db`, `sample-lab` and `sample-edge`. It checks the selected runbook and matches the durable approval scope. A write transaction serializes approval consumption and the terminal result. Retries cannot create a second sample. Unknown actions, arbitrary commands, device operations, wrong incidents and unsupported interventions are rejected. Request strings outside the allowlist are omitted from the audit payload.

## Evidence retrieval and interpretation

Each invocation works on one run with up to 128 normalized input observations, 32 services and 32 entries per dependency list. MELT tools return at most 32 observations each. Each returned observation retains its reference and synthetic provenance. The scoped query includes the deployment environment, case services, strong correlation or trace IDs, and a time interval from one second before the first detection through ten minutes after it. The pre-roll covers parent spans that began just before a metric or event. Another incident's detected references are excluded. Direct-service metrics, events and logs are filtered by service. Request-linked trace spans may cross service boundaries.

The dependency tool returns modeled upstream consumers and inventory gaps. Ownership comes from the service catalogue. The runbook tool reads the trusted local catalogue. Its entries specify owner, preconditions, investigation steps, proposed action, approval, verification criteria and rollback considerations. The three executable entries name data-only sample generators. Cascade and insufficient-evidence recommendations finish at owner review.

The investigation policy requires corroborating service/rule pairs. A laboratory timeout must cite the failing span. A cascade must have the configured consumer/dependency edges and corresponding parent/child spans in the same trace as the cited symptoms. Missing context, truncated results, relevant quarantined references or contradictory span descriptions route to review. Each recommendation also records the need for operator confirmation of business impact and cause. A dependency path establishes possible exposure. Independent observations would be needed to verify an outage or its cause. No numeric confidence score is produced. [Local investigation policy and runbooks](../config/investigation.json)

## Persistence and verification semantics

The local SQLite journal is `data/generated/operations.sqlite3`, under the existing Git and Docker exclusions. A run stores its ID, scenario, actual UTC start, baseline normalized observations, detection ledgers, topology snapshot and quarantined variants. The audit records sequence, UTC time, measured elapsed nanoseconds, lifecycle state, tool, input scope, returned references or configuration, decision outcome and next action. Recommendation records retain the selected runbook. Verification records retain normalized post-action observations and the detector result. Elapsed times measure local processing intervals and exclude the operator's time between commands. UTC audit timestamps capture that gap.

Original and post-action observations live in separate records. Fresh synthetic samples begin one fixture minute after the last detected symptom. The `clear` fixture emits healthy values, while `persist` repeats the configured fault for the target service. Both choices pass through the same verification code. A VERIFIED result applies to that isolated sample. It establishes neither remediation effectiveness in a real estate nor the underlying cause.

The journal appends inside SQLite transactions and uses update/delete triggers. Run IDs and actual execution timestamps vary on each execution. The same fixture yields the same original evidence and investigation decisions. The local filesystem and checked-in configuration are trusted. Production would require authenticated operator identity, tenant isolation, independently protected audit storage, retention controls and performance testing.

## Enterprise LLM integration proposal

The implemented orchestrator uses deterministic Python rules and local data. A future enterprise deployment could add a model to draft explanations under the following boundaries.

| Control | Proposed behavior |
| --- | --- |
| Retrieval grounding | Pass bounded incident-scoped evidence and vetted runbook versions. Require citations for each hypothesis and validate references against the retrieved set. Preserve missing evidence explicitly. |
| Tool allowlists | Route model requests through typed, stage-specific read operations. Validate scope and result size server-side. Exclude simulation and approval capabilities from model credentials. |
| Independent authorization | Bind human identity, tenant, incident, action version, expiry and one-time use in a separate authorization service. Keep verification independent of the model's narrative. |
| Prompt injection protection | Treat log content, retrieved text and runbook prose as data. Isolate instructions, reject embedded tool directives, validate structured output and keep secrets outside model context. |
| Evaluation and monitoring | Replay independent ledgers, simultaneous unrelated incidents, missing spans, conflicting samples, rejected approvals and failed recovery. Monitor citation coverage, unsupported causal claims, over-grouping, refusals and operator overrides. |
| Cost and token controls | Set per-case budgets, cap retrieval and response size, restrict model choice and tool turns, monitor usage by tenant, and fall back to deterministic investigation on budget exhaustion. |

## Validation

```powershell
py -3.12 -B -m unittest discover -v
py -3.12 -B scripts/measure_reuse.py --scope phase1
py -3.12 -B scripts/measure_reuse.py --scope current
```

A registered Python 3.11 installation can use `py -3.11` for the same commands. The portable 3.11 interpreter used on this machine runs the full suite with the repository explicitly added to its isolated import path.

```powershell
$py311 = (Get-ChildItem "$env:TEMP\nexus-py311-*\runtime\python.exe" | Select-Object -First 1).FullName
& $py311 -B -c "import os,runpy,sys; sys.path.insert(0,os.getcwd()); runpy.run_module('unittest',run_name='__main__')" discover -v
```
