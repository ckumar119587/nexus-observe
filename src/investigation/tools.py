"""Read-only retrieval over one finite Phase 1 batch and one incident."""
from datetime import datetime, timedelta
from copy import deepcopy

from src.drio.operational_events import WINDOW
from src.drio.topology import impact

SIGNALS = {"metrics": "metric", "events": "event", "logs": "log", "traces": "trace"}
LIMIT = 32


class EvidenceTools:
    signals = tuple(SIGNALS)

    def __init__(self, case, evidence, topology, catalog, excluded_refs=()):
        ledger = case["ledger"]
        self.services = {entry["service"] for entry in ledger}
        self.refs = {entry["evidence_ref"] for entry in ledger}
        self.excluded = frozenset(excluded_refs)
        self.topology = topology
        self.catalog = catalog
        self.correlations = {entry["correlation_id"] for entry in ledger if entry["correlation_id"]}
        self.traces = {entry["trace_id"] for entry in ledger if entry["trace_id"]}
        start = min(datetime.fromisoformat(entry["timestamp"]) for entry in ledger)
        # Pre-roll includes the parent spans that start just before a fault reading.
        self.start, self.end = start - timedelta(seconds=1), start + WINDOW
        self.scope = {"case_id": case["case_id"], "services": sorted(self.services),
                      "correlation_ids": sorted(self.correlations), "trace_ids": sorted(self.traces),
                      "from_utc": self.start.isoformat(), "through_utc": self.end.isoformat(),
                      "environment": "synthetic-demo", "limit": LIMIT}
        if len(evidence) > 128 or len(topology["services"]) > LIMIT or len(catalog) > LIMIT:
            raise ValueError("Evidence inventory exceeds demo limits")
        self.rows = [e for e in evidence if self.matches(e)]

    def matches(self, row):
        if (row["evidence_ref"] in self.excluded or row["provenance"] != "synthetic"
                or row["environment"] != "synthetic-demo" or
                not self.start <= datetime.fromisoformat(row["timestamp"]) <= self.end):
            return False
        correlation = row["correlation_id"]
        if correlation and self.correlations:
            return correlation in self.correlations
        return row["evidence_ref"] in self.refs or (
            row["trace_id"] is not None and row["trace_id"] in self.traces)

    def read(self, tool):
        if tool in SIGNALS:
            rows = [e for e in self.rows if e["signal_type"] == SIGNALS[tool]
                    and (tool == "traces" or e["component"] in self.services)]
            # Retain detected observations first if contextual telemetry fills the limit.
            rows.sort(key=lambda e: (e["evidence_ref"] not in self.refs, e["timestamp"], e["event_id"]))
            return deepcopy(rows[:LIMIT]), len(rows) > LIMIT
        view = impact(self.services, self.topology)
        if tool == "dependencies":
            return {k: v for k, v in view.items() if k != "owners"}, False
        if tool == "ownership":
            return view["owners"], False
        if tool == "runbooks":
            return deepcopy(self.catalog), False
        raise PermissionError("Tool outside the retrieval allowlist")
