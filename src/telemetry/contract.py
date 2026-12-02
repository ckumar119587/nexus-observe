"""Validate the local synthetic wire format and normalize into immutable DRIO evidence."""
from math import isfinite
import re

from src.drio.operational_events import event, identifier

FIELDS = {"resource", "timestamp", "signal_type", "severity_text", "source", "evidence_ref",
          "provenance", "correlation_id", "trace_id", "span_id", "parent_span_id", "attributes"}
RESOURCE_FIELDS = {"service.name", "deployment.environment.name", "nexus.platform"}
PLATFORMS = {"AWS", "Azure", "GCP", "On-premises Oracle", "Medical edge", "Salesforce", "Workday", "Jira"}
METRICS = {"network.packet.loss": "%", "operation.duration": "ms"}
EVENTS = {"CHECK_PASSED", "REQUEST_TIMEOUT", "LINK_DOWN", "DELIVERY_DELAY", "JOB_FAILED"}
LOGS = {"PROBE_OK", "SLOW_QUERY", "UPSTREAM_TIMEOUT"}


def fields(value, expected):
    if not isinstance(value, dict) or value.keys() != expected:
        raise ValueError("Unexpected or missing fixture fields")


def hex_id(value, length):
    return (isinstance(value, str) and len(value) == length and
            re.fullmatch("[0-9a-f]+", value) is not None and int(value, 16) != 0)


def numeric(value):
    return type(value) in (int, float) and 0 <= value <= 1e15 and isfinite(value)


def validate_attributes(signal, attrs):
    if signal == "metric":
        fields(attrs, {"metric.name", "unit", "value"})
        name, unit, value = attrs["metric.name"], attrs["unit"], attrs["value"]
        if (not isinstance(name, str) or name not in METRICS or unit != METRICS[name]
                or not numeric(value) or (unit == "%" and value > 100)):
            raise ValueError("Invalid metric name, unit or measurement")
        return name
    if signal == "trace":
        fields(attrs, {"span.name", "duration_ms", "status.code"})
        if attrs["span.name"] != "synthetic.probe" or not numeric(attrs["duration_ms"]) or attrs["status.code"] not in ("OK", "ERROR"):
            raise ValueError("Invalid span")
        return attrs["span.name"]
    key, allowed = ("event.name", EVENTS) if signal == "event" else ("log.code", LOGS)
    fields(attrs, {key})
    if not isinstance(attrs[key], str) or attrs[key] not in allowed:
        raise ValueError("Unsupported fixture code")
    return attrs[key]


def normalize(row):
    fields(row, FIELDS)
    res = row["resource"]
    fields(res, RESOURCE_FIELDS)
    service = identifier(res["service.name"])
    signal = row["signal_type"]
    if signal not in ("metric", "event", "log", "trace") or row["source"] != "fixture-" + signal:
        raise ValueError("Invalid signal or fixture source")
    if row["provenance"] != "synthetic" or row["severity_text"] not in ("INFO", "WARN", "ERROR"):
        raise ValueError("Invalid fixture provenance or severity")
    if (not service.startswith("syn-") or not isinstance(res["nexus.platform"], str)
            or res["nexus.platform"] not in PLATFORMS):
        raise ValueError("Invalid fixture resource")
    if res["deployment.environment.name"] != "synthetic-demo":
        raise ValueError("Invalid fixture environment")
    ref = row["evidence_ref"]
    ref_pattern = r"fixture/[A-F]/[A-Za-z0-9_.-]+/[a-z]+(?:/[A-Za-z0-9][A-Za-z0-9_.-]{0,95})?"
    if (not isinstance(ref, str) or not re.fullmatch(ref_pattern, ref)
            or ref.split("/")[2:4] != [service, signal]):
        raise ValueError("Invalid fixture reference")
    if not isinstance(row["timestamp"], str):
        raise ValueError("Invalid fixture timestamp")
    trace, span, parent = row["trace_id"], row["span_id"], row["parent_span_id"]
    if trace is not None and not hex_id(trace, 32):
        raise ValueError("Invalid trace ID")
    if span is not None and (trace is None or not hex_id(span, 16)):
        raise ValueError("Invalid span context")
    if signal == "trace" and (trace is None or span is None):
        raise ValueError("Span requires trace and span IDs")
    if parent is not None and (signal != "trace" or not hex_id(parent, 16) or parent == span):
        raise ValueError("Invalid parent span")
    kind = validate_attributes(signal, row["attributes"])
    return event(row["source"], ref, row["timestamp"], service, environment=res["deployment.environment.name"],
                 platform=res["nexus.platform"], signal_type=signal, kind=kind, severity=row["severity_text"],
                 provenance=row["provenance"], attributes=row["attributes"], correlation_id=row["correlation_id"],
                 trace_id=trace, span_id=span, parent_span_id=parent)
