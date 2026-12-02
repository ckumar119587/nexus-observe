"""Evaluate synthetic evidence and expose observed symptoms and modeled impact."""
from collections import Counter
from dataclasses import asdict

from src.drio.operational_events import correlate, deduplicate
from src.drio.topology import impact
from src.telemetry.contract import normalize

METRIC_RULES = {"operation.duration": (500, "duration.high"), "network.packet.loss": (20, "packet_loss.high")}


def detection(item):
    attrs = dict(item.attributes)
    if item.signal_type == "metric":
        threshold, rule = METRIC_RULES[item.event_type]
        if attrs["value"] >= threshold:
            return {"rule": rule, "value": attrs["value"], "threshold_inclusive": threshold, "unit": attrs["unit"]}
    elif item.signal_type == "trace":
        if attrs["status.code"] == "ERROR":
            return {"rule": "span.error", "status": "ERROR"}
    elif item.event_type not in ("CHECK_PASSED", "PROBE_OK"):
        return {"rule": item.signal_type + "." + item.event_type.lower(), "code": item.event_type}
    return None


def analyze(rows, topology, detail=False):
    canonical = [normalize(row) for row in rows]
    unique, conflicts = deduplicate(canonical)
    triggers = {}
    symptoms = []
    for item in unique:
        trigger = detection(item)
        if trigger:
            triggers[item.event_id] = trigger
            symptoms.append(item)
    cases = []
    for case in correlate(symptoms):
        ledger = [{"evidence_ref": e.evidence_ref, "event_id": e.event_id, "service": e.component,
                   "timestamp": e.timestamp, "correlation_id": e.correlation_id, "trace_id": e.trace_id,
                   "span_id": e.span_id, **triggers[e.event_id]} for e in case.events]
        cases.append({"case_id": case.case_id, "basis": case.basis, "provenance": case.events[0].provenance,
                      "ledger": ledger, "impact": impact({e.component for e in case.events}, topology)})
    report = {"provenance": "synthetic", "input_count": len(canonical), "accepted_count": len(unique),
              "signals": dict(sorted(Counter(i.signal_type for i in unique).items())),
              "platforms": dict(sorted(Counter(i.platform for i in unique).items())),
              "conflicting_references": conflicts, "detections": len(symptoms), "cases": cases}
    if detail:
        report["observations"] = rows
        report["evidence"] = [asdict(item) for item in unique]
    return report
