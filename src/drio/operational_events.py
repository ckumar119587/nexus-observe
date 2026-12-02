"""Canonical evidence and bounded correlation. See docs/drio-reuse-manifest.md."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import re


WINDOW = timedelta(minutes=10)
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}")


def identifier(value):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ValueError("Invalid evidence identifier")
    return value


def digest(*parts):
    return sha256(json.dumps(parts, separators=(",", ":")).encode()).hexdigest()[:32]


def utc(value):
    instant = datetime.fromisoformat(value)
    if instant.utcoffset() is None:
        raise ValueError("Evidence timestamp requires a timezone")
    return instant.astimezone(timezone.utc).isoformat(timespec="microseconds")


@dataclass(frozen=True)
class Event:
    event_id: str
    source: str
    timestamp: str
    component: str
    environment: str
    platform: str
    signal_type: str
    event_type: str
    severity: str
    evidence_ref: str
    provenance: str
    correlation_id: str | None
    trace_id: str | None
    span_id: str | None
    parent_span_id: str | None
    attributes: tuple[tuple[str, str | float | int], ...]


def event(source, ref, at, component, *, environment, platform, signal_type, kind,
          severity, provenance, attributes, correlation_id=None, trace_id=None,
          span_id=None, parent_span_id=None):
    return Event(digest(source, ref), source, utc(at), identifier(component),
                 identifier(environment), platform, signal_type, kind, severity, ref,
                 provenance, identifier(correlation_id) if correlation_id is not None else None,
                 trace_id, span_id, parent_span_id, tuple(sorted(attributes.items())))


@dataclass
class Case:
    case_id: str
    basis: str
    events: list[Event]


def deduplicate(events):
    """Replay one immutable source reference once. Quarantine conflicting versions."""
    unique, conflicts = {}, set()
    for item in events:
        previous = unique.setdefault(item.event_id, item)
        if previous != item:
            conflicts.add(item.event_id)
    accepted = sorted((item for key, item in unique.items() if key not in conflicts),
                      key=lambda item: (item.timestamp, item.event_id))
    return accepted, sorted((unique[key].source, unique[key].evidence_ref) for key in conflicts)


def correlate(events):
    """Group unique detections by strong identifiers within a first-event window."""
    groups = defaultdict(list)
    for item in sorted(events, key=lambda e: (e.timestamp, e.event_id)):
        if item.correlation_id:
            key = ("correlation", item.correlation_id)
        elif item.trace_id:
            key = ("trace", item.trace_id)
        else:
            key = ("single observation", item.event_id)
        scope = (item.provenance, item.environment, key)
        bucket = groups[scope]
        if not bucket or (datetime.fromisoformat(item.timestamp) -
                          datetime.fromisoformat(bucket[-1].events[0].timestamp)) > WINDOW:
            bucket.append(Case(digest(scope, item.event_id), key[0], []))
        bucket[-1].events.append(item)
    return sorted((case for bucket in groups.values() for case in bucket),
                  key=lambda case: (case.events[0].timestamp, case.case_id))
