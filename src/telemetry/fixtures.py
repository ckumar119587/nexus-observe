"""A fixed clock, named requests and explicit parent spans make every replay identical."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.drio.operational_events import digest

CONFIG = Path(__file__).resolve().parents[2] / "config" / "topology.json"
CLOCK = datetime(2026, 1, 15, 9, tzinfo=timezone.utc)
# Simulated request instrumentation, distinct from the configured impact model.
REQUEST_PATH = ("syn-patient", "syn-delivery", "syn-lab", "syn-processor", "syn-db")
SCENARIOS = {
    "A": ("Healthy environment", {}),
    "B": ("Database latency", {
        ("syn-db", "metric"): 840, ("syn-db", "log"): "SLOW_QUERY",
    }),
    "C": ("Laboratory API timeout", {
        ("syn-lab", "event"): "REQUEST_TIMEOUT", ("syn-lab", "trace"): "ERROR",
    }),
    "D": ("Medical edge connectivity interruption", {
        ("syn-edge", "metric"): 85, ("syn-edge", "event"): "LINK_DOWN",
    }),
    "E": ("Multi-service cascading symptoms", {
        ("syn-db", "metric"): 1200, ("syn-processor", "log"): "UPSTREAM_TIMEOUT",
        ("syn-lab", "trace"): "ERROR", ("syn-delivery", "event"): "DELIVERY_DELAY",
    }),
    "F": ("Unrelated simultaneous alerts", {
        ("syn-db", "metric"): 910, ("syn-hr", "event"): "JOB_FAILED",
    }),
}


def load_topology():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def generate(scenario, topology):
    """Emit one metric, event, log and span per service. No external inputs or I/O."""
    changes = SCENARIOS[scenario][1]
    rows = []
    # A missing instrumented service starts a separate trace at the next service.
    contexts = {}
    for index, member in enumerate(REQUEST_PATH):
        if member in topology["services"]:
            previous = REQUEST_PATH[index - 1] if index else None
            if previous in contexts:
                root, depth, _ = contexts[previous]
                contexts[member] = (root, depth + 1, previous)
            else:
                contexts[member] = (member, 0, None)
    for service, metadata in sorted(topology["services"].items()):
        request, depth, parent_service = contexts.get(service, (service, 0, None))
        trace = digest(scenario, request, "trace")
        span = digest(scenario, service, "span")[:16]
        parent = digest(scenario, parent_service, "span")[:16] if parent_service else None
        metric = "network.packet.loss" if service == "syn-edge" else "operation.duration"
        log_code = changes.get((service, "log"), "PROBE_OK")
        event_name = changes.get((service, "event"), "CHECK_PASSED")
        payloads = {
            "metric": {"metric.name": metric, "unit": "%" if service == "syn-edge" else "ms",
                       "value": changes.get((service, "metric"), 0 if service == "syn-edge" else 25)},
            "event": {"event.name": event_name},
            "log": {"log.code": log_code},
            "trace": {"span.name": "synthetic.probe", "duration_ms": 100 - 10 * depth,
                      "status.code": changes.get((service, "trace"), "OK")},
        }
        for signal, attributes in payloads.items():
            # Instantaneous readings occur during the child and parent spans.
            offset_ms = depth if signal == "trace" else 20
            timestamp = (CLOCK + timedelta(milliseconds=offset_ms)).isoformat()
            abnormal = ((signal == "event" and event_name != "CHECK_PASSED") or
                        (signal == "log" and log_code != "PROBE_OK") or
                        (signal == "trace" and attributes["status.code"] == "ERROR"))
            rows.append({
                "resource": {"service.name": service, "deployment.environment.name": "synthetic-demo",
                             "nexus.platform": metadata["platform"]},
                "timestamp": timestamp, "signal_type": signal, "severity_text": "ERROR" if abnormal else "INFO",
                "source": "fixture-" + signal, "evidence_ref": f"fixture/{scenario}/{service}/{signal}",
                "provenance": "synthetic", "correlation_id": f"syn-{scenario}-{request}",
                "trace_id": None if signal == "metric" else trace,
                "span_id": None if signal == "metric" else span,
                "parent_span_id": parent if signal == "trace" else None,
                "attributes": attributes,
            })
    return rows
