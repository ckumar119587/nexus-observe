# Synthetic scenario catalog

## Phase 2 investigation and simulation outcomes

| Fixture | Runbook and evidence decision | Synthetic outcome |
| --- | --- | --- |
| A | Zero incidents. No investigation or approval is needed. | No post-action batch |
| B | DB-01 cites the database measurement and slow-query log. | Clear sample VERIFIED, four observations and zero detections. Persisting fault UNRESOLVED, four observations and two detections including the 840 ms reading. |
| C | LAB-01 cites the timeout event and its failed span. | Clear sample VERIFIED, four observations and zero detections |
| D | EDGE-01 cites gateway packet loss and link-down evidence. | Clear sample VERIFIED, four observations and zero detections |
| E | CASCADE-01 cites four symptoms and corroborating trace and dependency links. | RECOMMENDED for owner review |
| F | Two independent REVIEW-01 recommendations. The database has a lone latency observation, and Workday has a separate job failure. | Two distinct cases remain RECOMMENDED for owner review |

The Phase 1 counts below describe the original observations. Post-action samples have separate evidence identities. [Phase 2 commands and verification criteria](intelligent-operations.md)

Each scenario emits 11 metrics, 11 events, 11 logs and 11 spans across 11 services. A trace observation is a single span. The five instrumented result-read services share one trace. Six other services each emit a root span, giving seven distinct traces per scenario. Every raw and canonical observation carries synthetic provenance.

The six runs yield **264 observations**, **12 detections** and **6 cases**. Each signal type contributes 66 observations. Per run, AWS contributes 4, Azure 8, GCP 4, on-premises Oracle 12, medical edge 4, Salesforce 4, Workday 4 and Jira 4.

## Evidence ledgers

All references below have the prefix `fixture/<scenario>/`. Each brace-delimited group is the full set of evidence references for one expected case. The independent machine-readable ledger also records the exact rule for each reference. [Expected ledgers](../tests/expected_ledgers.json)

| Scenario | Expected case membership | Detections / cases | Interpretation |
| --- | --- | ---: | --- |
| A · Healthy | Empty ledger | 0 / 0 | Normal readings and successful checks remain available in detailed evidence. |
| B · Database latency | {`syn-db/metric`, `syn-db/log`} | 2 / 1 | 840 ms exceeds the duration threshold. The same request emits a slow-query code. Result processing, laboratory API, delivery and patient services are modeled consumers. |
| C · Laboratory API timeout | {`syn-lab/event`, `syn-lab/trace`} | 2 / 1 | A request-timeout event and error span identify the laboratory API. Delivery and patient services depend on it. |
| D · Medical edge connectivity interruption | {`syn-edge/metric`, `syn-edge/event`} | 2 / 1 | The simulated gateway reports 85% packet loss and a link-down event. Its laboratory API consumer connects the symptoms to the delivery chain. |
| E · Multi-service cascading symptoms | {`syn-db/metric`, `syn-processor/log`, `syn-lab/trace`, `syn-delivery/event`} | 4 / 1 | A 1,200 ms database measurement, processing timeout, laboratory error span and delivery-delay event share a request. Patient services are a potential consumer. The ledger records the association without assigning a root cause. |
| F · Unrelated simultaneous alerts | {`syn-db/metric`} and {`syn-hr/event`} | 2 / 2 | A 910 ms database reading and a Workday job failure share the exact UTC timestamp. Each has its own request ID. Only the database case reaches patient services. |

## Detection rules and replay

The duration threshold is inclusive at 500 ms. Packet loss triggers at 20% or higher. The metric is an independent fixture measurement and the span duration describes its own simulated operation. A trace with error status, a recognized failure event or a recognized fault log each triggers one rule. Successful codes remain in the normalized evidence.

Every run starts at 09:00:00 UTC on 15 January 2026. Non-span readings occur 20 ms into the fixture. Parent and child spans have deterministic, nested times. Scenario F's two detections occur at `2026-01-15T09:00:00.020000+00:00`. Synchronized clocks, a shared environment and adjacent positions in a timeline do not establish causality. Only explicit identifiers group symptoms, and only configured relationships propagate possible impact.

To inspect the raw synthetic inputs, trace links, normalized evidence and case ledgers together:

```powershell
py -3.11 -B -m src.demo --scenario F --detail
```
