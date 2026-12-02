from collections import Counter
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta
import json
from pathlib import Path
import unittest

from src.correlation.pipeline import analyze, detection
from src.drio.operational_events import correlate, deduplicate, digest, event
from src.drio.topology import impact
from src.telemetry.contract import normalize
from src.telemetry.fixtures import SCENARIOS, generate, load_topology

TOPOLOGY = load_topology()
ORACLE = json.loads(Path(__file__).with_name("expected_ledgers.json").read_text(encoding="utf-8"))
AT = "2026-01-15T09:00:00Z"


def observation(ref, at=AT, **context):
    return event("fixture-log", ref, at, "syn-test", environment="synthetic-demo", platform="AWS",
                 signal_type="log", kind="SLOW_QUERY", severity="ERROR", provenance="synthetic",
                 attributes={"log.code": "SLOW_QUERY"}, **context)


class ContractTests(unittest.TestCase):
    def test_generation_and_estate_coverage(self):
        for key in SCENARIOS:
            with self.subTest(key=key):
                rows = generate(key, TOPOLOGY)
                self.assertEqual(rows, generate(key, TOPOLOGY))
                events = [normalize(row) for row in rows]
                self.assertEqual(len({e.event_id for e in events}), 44)
                self.assertEqual(Counter(e.signal_type for e in events), dict.fromkeys(("metric", "event", "log", "trace"), 11))
                self.assertEqual(Counter(e.platform for e in events), {
                    "AWS": 4, "Azure": 8, "GCP": 4, "On-premises Oracle": 12, "Medical edge": 4,
                    "Salesforce": 4, "Workday": 4, "Jira": 4,
                })

    def test_synthetic_provenance_through_report(self):
        for key in SCENARIOS:
            report = analyze(generate(key, TOPOLOGY), TOPOLOGY, detail=True)
            for row in report["observations"] + report["evidence"] + report["cases"] + [report]:
                self.assertEqual(row["provenance"], "synthetic")
            self.assertTrue(all(e["component"].startswith("syn-") for e in report["evidence"]))

    def test_drio_contract_identity_and_utc(self):
        first = observation("fixture-1", correlation_id="syn-A")
        replay = observation("fixture-1", "2026-01-15T11:00:00+02:00", correlation_id="syn-A")
        self.assertEqual(first, replay)
        self.assertEqual(first.event_id, digest("fixture-log", "fixture-1"))
        self.assertEqual(first.timestamp, "2026-01-15T09:00:00.000000+00:00")
        with self.assertRaises(ValueError):
            observation("fixture-1", at="2026-01-15T09:00:00")
        with self.assertRaises(ValueError):
            observation("fixture-1", correlation_id="contains spaces")

    def test_schema_rejects_malformed_melt(self):
        templates = {row["signal_type"]: row for row in generate("A", TOPOLOGY)}
        invalid = [
            ("metric", "attributes", {"metric.name": "operation.duration", "unit": "s", "value": 3}),
            ("metric", "attributes", {"metric.name": "operation.duration", "unit": "ms", "value": float("nan")}),
            ("event", "attributes", {"event.name": "unexpected"}),
            ("log", "attributes", {"log.code": "PROBE_OK", "body": "unstructured"}),
            ("trace", "attributes", {"span.name": "synthetic.probe", "status.code": "OK", "duration_ms": -1}),
            ("trace", "trace_id", "0" * 32), ("trace", "span_id", None), ("event", "trace_id", None),
            ("trace", "parent_span_id", templates["trace"]["span_id"]),
            ("log", "severity_text", "unknown"), ("metric", "source", "live"),
            ("metric", "provenance", "observed"), ("log", "evidence_ref", "../external"),
            ("log", "timestamp", AT[:-1]), ("log", "correlation_id", ""),
        ]
        for signal, field, value in invalid:
            with self.subTest(signal=signal, field=field, value=value), self.assertRaises(ValueError):
                normalize({**templates[signal], field: value})
        for field in templates["log"]:
            with self.subTest(missing=field), self.assertRaises(ValueError):
                normalize({k: v for k, v in templates["log"].items() if k != field})

    def test_trace_and_span_relationships(self):
        for key in SCENARIOS:
            events = [normalize(row) for row in generate(key, TOPOLOGY)]
            traces = [e for e in events if e.signal_type == "trace"]
            spans = {(e.trace_id, e.span_id): e for e in traces}
            self.assertEqual(len(spans), len(traces))
            roots = Counter(e.trace_id for e in traces if e.parent_span_id is None)
            self.assertEqual(roots, dict.fromkeys({e.trace_id for e in traces}, 1))
            parents = {}
            for e in events:
                if e.span_id:
                    self.assertEqual(spans[e.trace_id, e.span_id].component, e.component)
                if e.parent_span_id:
                    parent = spans[e.trace_id, e.parent_span_id]
                    parents[e.component] = parent.component
                    def interval(item):
                        start = datetime.fromisoformat(item.timestamp)
                        return start, start + timedelta(milliseconds=dict(item.attributes)["duration_ms"])
                    start, end = interval(e)
                    parent_start, parent_end = interval(parent)
                    self.assertLessEqual(parent_start, start)
                    self.assertLessEqual(end, parent_end)
            self.assertEqual(parents, {"syn-delivery": "syn-patient", "syn-lab": "syn-delivery",
                                       "syn-processor": "syn-lab", "syn-db": "syn-processor"})


class CorrelationTests(unittest.TestCase):
    def test_window_is_anchored_and_replay_is_order_independent(self):
        a = observation("a", correlation_id="m1")
        b = observation("b", "2026-01-15T11:10:00+02:00", correlation_id="m1")
        c = observation("c", "2026-01-15T09:10:00.000001Z", correlation_id="m1")
        grouped = correlate(deduplicate([c, a, b, a])[0])
        self.assertEqual(grouped, correlate(deduplicate([b, c, a])[0]))
        self.assertEqual([len(g.events) for g in grouped], [2, 1])

    def test_scope_and_no_time_only_grouping(self):
        a, b = observation("1"), observation("2")
        self.assertEqual(len(correlate([a, b])), 2)
        a, b = replace(a, trace_id="a"*32), replace(b, trace_id="a"*32)
        self.assertEqual(correlate([a, b])[0].basis, "trace")
        self.assertEqual(len(correlate([a, b])), 1)
        for change in (dict(environment="another-demo"), dict(provenance="another-source"),
                       dict(trace_id="b"*32)):
            self.assertEqual(len(correlate([a, replace(b, **change)])), 2)

    def test_duplicate_prevention_and_conflict_quarantine(self):
        rows = generate("B", TOPOLOGY)
        first = analyze(rows, TOPOLOGY)
        replayed = analyze(list(reversed(rows)) + rows, TOPOLOGY)
        self.assertEqual(replayed, {**first, "input_count": 88})
        metric = next(r for r in rows if r["evidence_ref"] == "fixture/B/syn-db/metric")
        altered = {**metric, "attributes": {**metric["attributes"], "value": 30}}
        for combined in (rows + [altered], [altered] + rows):
            result = analyze(combined, TOPOLOGY)
            self.assertEqual(result["conflicting_references"], [("fixture-metric", metric["evidence_ref"])])
            self.assertEqual((result["accepted_count"], result["detections"]), (43, 1))

    def test_threshold_boundaries(self):
        metrics = {e.event_type: e for e in map(normalize, generate("A", TOPOLOGY)) if e.signal_type == "metric"}
        for name, limit in [("operation.duration", 500), ("network.packet.loss", 20)]:
            for value in [limit - 0.1, limit, limit + 0.1]:
                attrs = {**dict(metrics[name].attributes), "value": value}
                item = replace(metrics[name], attributes=tuple(sorted(attrs.items())))
                self.assertEqual(detection(item) is not None, value >= limit)

    def test_unknown_dependency_and_ownership(self):
        config = deepcopy(TOPOLOGY)
        view = impact({"syn-issues", "syn-unmapped"}, config)
        self.assertEqual(view["unknown_services"], ["syn-unmapped"])
        self.assertEqual(view["unknown_dependency_lists"], ["syn-issues"])
        self.assertIsNone(view["owners"]["syn-issues"])
        self.assertEqual(view["depends_on"], [])
        config["dependencies"]["syn-issues"] = ["syn-unmapped"]
        self.assertEqual(impact({"syn-issues"}, config)["unresolved_edges"], [["syn-issues", "syn-unmapped"]])
        self.assertEqual(impact({"syn-unmapped"}, config)["potential_consumers"], ["syn-issues"])
        self.assertEqual(impact({"syn-host"}, config)["unknown_dependency_lists"], [])

    def test_topology_direction_and_cycles(self):
        view = impact({"syn-network"}, TOPOLOGY)
        self.assertEqual(view["potential_consumers"], ["syn-delivery", "syn-edge", "syn-lab", "syn-patient"])
        self.assertNotIn("syn-processor", view["potential_consumers"])
        config = deepcopy(TOPOLOGY)
        config["dependencies"]["syn-lab"].append("syn-patient")
        self.assertIn(["syn-lab", "syn-patient"], impact({"syn-db"}, config)["depends_on"])


class ScenarioTests(unittest.TestCase):
    def test_late_sample_starts_a_new_case_through_pipeline(self):
        rows = generate("B", TOPOLOGY)
        metric = next(row for row in rows if row["evidence_ref"] == "fixture/B/syn-db/metric")
        late = {**metric, "evidence_ref": metric["evidence_ref"] + "/retry",
                "timestamp": "2026-01-15T09:10:00.020001Z"}
        report = analyze(rows + [late], TOPOLOGY)
        self.assertEqual([len(case["ledger"]) for case in report["cases"]], [2, 1])

    def test_all_expected_evidence_ledgers(self):
        self.assertEqual(set(SCENARIOS), set(ORACLE))
        for key, expected in ORACLE.items():
            with self.subTest(scenario=key):
                report = analyze(generate(key, TOPOLOGY), TOPOLOGY)
                actual = [{entry["evidence_ref"]: entry["rule"] for entry in case["ledger"]}
                          for case in report["cases"]]
                self.assertCountEqual(actual, expected)
                self.assertEqual(report["detections"], sum(map(len, expected)))
                self.assertEqual(report["conflicting_references"], [])

    def test_healthy_environment(self):
        report = analyze(generate("A", TOPOLOGY), TOPOLOGY)
        self.assertEqual((report["accepted_count"], report["detections"], report["cases"]), (44, 0, []))

    def test_database_latency_and_modeled_patient_impact(self):
        case, = analyze(generate("B", TOPOLOGY), TOPOLOGY)["cases"]
        self.assertEqual(case["impact"]["evidenced"], ["syn-db"])
        self.assertEqual(case["impact"]["potential_consumers"], ["syn-delivery", "syn-lab", "syn-patient", "syn-processor"])
        self.assertEqual(case["impact"]["owners"]["syn-db"], "demo-data")

    def test_unrelated_simultaneous_alerts(self):
        cases = analyze(generate("F", TOPOLOGY), TOPOLOGY)["cases"]
        self.assertEqual(len(cases), 2)
        self.assertEqual(len({case["ledger"][0]["timestamp"] for case in cases}), 1)
        self.assertEqual(len({case["ledger"][0]["correlation_id"] for case in cases}), 2)
        workday, = [case for case in cases if case["impact"]["evidenced"] == ["syn-hr"]]
        self.assertEqual(workday["impact"]["potential_consumers"], [])
        self.assertTrue(any("syn-patient" in case["impact"]["potential_consumers"] for case in cases))
