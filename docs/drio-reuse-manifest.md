# DRIO reuse manifest

NEXUS inspected the four requested Git blobs at VOYAGE 360 tag `voyage360-v1.0.0`, commit `d3945b56b9b50757826ce9c9b0ace5e6c6874b4c`. Source reads used Git object access. The local demo and tests run independently of the reference repository.

| Frozen source path | Git blob | Disposition |
| --- | --- | --- |
| src/operational_events.py | `62142d85e34a26785c99ca7d9ffbfbfedc1848d5` | Extracted identity, UTC normalization, event construction and bounded case processing into `src/drio/operational_events.py`. |
| src/investigation.py | `67ce08c3b81b93cc3ca445e7601a05da0ed66880` | Adapted the `impact` traversal into `src/drio/topology.py`. |
| config/investigation.json | `97542e7b65b6a4e2dd7a21c3c9ec94fdf12c60c6` | Inspected service and dependency mapping. NEXUS supplies new inventory, ownership, edges, rules and fixtures. |
| tests/test_investigation.py | `ce0f67382db5df6aae82ebbbb15184fea756a5fa` | Adapted contract, timezone, anchored window, replay, key isolation and graph-direction test patterns into `tests/test_foundation.py`. |

## Component lineage

| Classification | VOYAGE → NEXUS definitions | What carried over or changed |
| --- | --- | --- |
| Copied | `identifier → identifier`, `digest → digest`, `utc → utc` | Same identifier validation, deterministic truncated SHA-256 over serialized parts and timezone-aware UTC conversion. All three definitions match the source syntax trees. |
| Adapted | `Event → Event`, `event → event` | Frozen canonical event, source-reference identity, UTC ordering, provenance and validated context. Replaced voyage, record, domain and run context with MELT, environment and trace context. |
| Adapted | `Case → Case` | Stable case ID, grouping basis and ordered event list. Conflicts are reported at batch level since conflicted evidence is quarantined before grouping. |
| Adapted | `correlate → deduplicate` | Extracted source-reference replay reduction. Different content under one identity now quarantines every version. No run-ID enrichment. |
| Adapted | `correlate → correlate` | Preserved provenance partition, stable grouping, chronological ordering, singleton fallback and a ten-minute window anchored to the first observation. Added deployment scope and trace fallback. Removed voyage and record fallback keys. |
| Adapted | `impact → impact` | Preserved upstream traversal bounded by service count. Return stable IDs, owners, possible consumers and explicit gaps in the dependency inventory. |
| New | `load_topology`, `generate`, `fields`, `hex_id`, `numeric`, `validate_attributes`, `normalize`, `detection`, `analyze`, CLI `main` | Local fixture loading, eight-platform MELT generation, validation, normalization adapter, numeric and categorical rules, case ledgers and runnable reporting. |

The identifier pattern and ten-minute constant also carry over. Cruise reconciliation schemas, SQLite alerts, network-run archives, passenger/financial/KYC rules, embarkation topology, Grafana/Splunk/Couchbase fixture adapters, runbooks, dashboard routes and intervention logic stay outside the extracted DRIO package. The new tests use independent expected ledgers and exercise every scenario through the normal analysis pipeline.

## Historical Phase 1 measurement

The denominator is **19 top-level function and class definitions** across all Python modules under `src/`, including the CLI. Each destination definition counts once. For the reviewed mappings above, the audit compares the complete Python abstract syntax tree against the pinned Git source, ignoring source locations, comments and formatting. Exact means identical structure. Adapted means a documented derivation with a changed tree. Remaining runtime definitions count as new. The split of the original correlator into two destination definitions counts as two adapted definitions.

| Category | Definitions | Share |
| --- | ---: | ---: |
| Exact source matches | 3 | 15.8% |
| Adapted from identified source | 6 | 31.6% |
| Newly developed | 10 | 52.6% |

Thus **9 of 19 definitions (47.4%) have reviewed VOYAGE lineage**. Only three are exact matches. Adaptation attribution is an engineering judgment supported by the mapping and behavior tests. The inventory excludes imports, constants, tests, config, scripts and documents. It measures definition counts, without weighting by size, effort, value or time saved. The previously modeled 60% figure was a planning assumption.

Reproduce the inventory from the NEXUS root. The script verifies the tag target before comparing definitions.

```powershell
py -3.11 -B scripts/measure_reuse.py --reference ..\voyage360 --scope phase1
```

## Phase 2 measured scope

The current inventory covers **33 top-level runtime definitions** using the same counting method. Four match the tagged AST exactly, seven are adapted and 22 are new. The cumulative reviewed lineage is **11/33 (33.3%)**. Phase 2 added 14 definitions, including one exact reuse and one adaptation. Classes count once irrespective of their method count.

Both additions with lineage come from the frozen `src/investigation.py` blob identified above. NEXUS `src/drio/investigation.py::approval_guard` copies the recommendation-only guard and invokes it when producing findings. Its interface grants no execution authority. The separate synthetic dispatcher, approval persistence and one-use checks are new. NEXUS `investigate` adapts the original investigation interface and policy pattern of observed symptoms, cited hypothesis, missing evidence, conflict override, impact, runbook and guarded recommendation. The seven-tool investigation schedule, trace checks, healthcare fixture rules, SQLite journal, lifecycle, CLI and post-action verification were developed for NEXUS. The cruise archive readers, reconciliation hypotheses and operational runbooks stay in the source release.

```powershell
py -3.12 -B scripts/measure_reuse.py --reference ..\voyage360 --scope phase2
```

## Phase 3 measured scope

The cumulative executive application contains **43 top-level Python runtime definitions**. Four are exact source matches, seven are reviewed adaptations and 32 are new. The reviewed lineage is **11/43 (25.6%)**. Phase 3 adds ten definitions for HTTP presentation and transport, economics, and explicit investigation and verification stages. The Phase 1 and Phase 2 measurements retain their original denominators. The measurement excludes frontend assets, Docker configuration, tests, scripts and documentation. The VOYAGE visual approach informed the interface design and contributes zero definitions to the code-lineage count.

```powershell
py -3.12 -B scripts/measure_reuse.py --reference ..\voyage360 --scope current
```
