"""Finite, data-only simulation actions and independent verification."""
from datetime import datetime, timedelta

from src.correlation.pipeline import analyze
from src.drio.operational_events import digest
from src.telemetry.fixtures import generate

# Independent execution allowlist. Catalogue text never becomes an operation.
ACTIONS = {"sample-db": ("DB-01", "syn-db"), "sample-lab": ("LAB-01", "syn-lab"),
           "sample-edge": ("EDGE-01", "syn-edge")}
DOMAIN = "isolated-synthetic-fixture"


def permitted(runbook, action):
    return (isinstance(action, str) and action in ACTIONS and runbook["action_id"] == action
            and runbook["id"] == ACTIONS[action][0] and runbook["approval_required"] is True)


def post_batch(run_id, case, scenario, action, outcome, topology):
    if outcome not in ("clear", "persist"):
        raise ValueError("Unknown simulation fixture")
    service = ACTIONS[action][1]
    sample = generate("A" if outcome == "clear" else scenario, topology)
    base = max(datetime.fromisoformat(e["timestamp"]) for e in case["ledger"]) + timedelta(minutes=1)
    request = digest(run_id, case["case_id"], action, "post")
    rows = []
    for row in sample:
        if row["resource"]["service.name"] != service:
            continue
        signal = row["signal_type"]
        offset = 0 if signal == "trace" else 1
        rows.append({**row, "evidence_ref": f"fixture/{scenario}/{service}/{signal}/post-{request}",
                     "timestamp": (base + timedelta(milliseconds=offset)).isoformat(),
                     "correlation_id": request, "trace_id": None if signal == "metric" else request,
                     "span_id": None if signal == "metric" else request[:16], "parent_span_id": None})
    return rows


def verify(rows, service, topology):
    report = analyze(rows, topology, detail=True)
    coverage = {(e["component"], e["signal_type"]) for e in report["evidence"]}
    expected = {(service, signal) for signal in ("metric", "event", "log", "trace")}
    complete = coverage == expected and report["accepted_count"] == 4 and not report["conflicting_references"]
    passed = bool(complete and report["detections"] == 0)
    return {"state": "VERIFIED" if passed else "UNRESOLVED", "complete": bool(complete),
            "detections": report["detections"], "cases": report["cases"], "evidence": report["evidence"],
            "provenance": "synthetic", "domain": DOMAIN}
