from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from src.drio.investigation import approval_guard
from src.investigation.journal import Journal
from src.investigation.operations import request, start
from src.investigation.recovery import verify
from src.investigation.tools import EvidenceTools
from src.telemetry.fixtures import generate, load_topology


class OperationsTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.journal = Journal(Path(temp.name) / "demo.sqlite3")
        self.topology = load_topology()

    def launch(self, scenario="B", **kwargs):
        rid = start(self.journal, scenario, **kwargs)
        return self.journal.replay(rid)

    def finding(self, run, index=0):
        entries = [r for r in run["audit"] if r["operation"] == "assess"]
        return entries[index]["detail"]["investigation"]

    def command(self, run, op, action="sample-db", **kwargs):
        case = run["baseline"]["cases"][0]["case_id"]
        kwargs.setdefault("approval_incident", case)
        return request(self.journal, run["run_id"], case, op, action, **kwargs)

    def test_tool_scope_provenance_time_and_limits(self):
        run = self.launch("F")
        case = next(c for c in run["baseline"]["cases"] if c["impact"]["evidenced"] == ["syn-db"])
        evidence = run["baseline"]["evidence"]
        sample = next(e for e in evidence if e["evidence_ref"] == "fixture/F/syn-db/metric")
        extras = [{**sample, "timestamp": "2026-01-16T09:00:00.000000+00:00"},
                  {**sample, "environment": "other"}, {**sample, "provenance": "foreign"}]
        tool = EvidenceTools(case, evidence + extras, self.topology, {})
        metrics, truncated = tool.read("metrics")
        self.assertEqual(metrics, [sample])
        self.assertFalse(truncated)
        self.assertFalse(any(e["component"] == "syn-hr" for e in tool.rows))
        for name in tool.signals:
            for row in tool.read(name)[0]:
                self.assertTrue(row["evidence_ref"])
                self.assertEqual(row["provenance"], "synthetic")
        bounded = EvidenceTools(case, evidence + [sample] * 35, self.topology, {})
        self.assertEqual(len(bounded.read("metrics")[0]), 32)
        self.assertTrue(bounded.read("metrics")[1])
        with self.assertRaises(PermissionError):
            tool.read("execute")
        with self.assertRaises(ValueError):
            EvidenceTools(case, evidence * 3, self.topology, {})

    def test_trace_backed_cascade_and_missing_link(self):
        cascade = self.finding(self.launch("E"))
        self.assertEqual(cascade["runbook"]["id"], "CASCADE-01")
        self.assertIn(["syn-processor", "syn-db"], cascade["span_edges"])
        self.assertIn("fixture/E/syn-processor/trace", cascade["references"])
        topology = deepcopy(self.topology)
        topology["dependencies"]["syn-processor"] = []
        finding = self.finding(self.launch("E", topology=topology))
        self.assertEqual(finding["runbook"]["id"], "REVIEW-01")
        self.assertEqual(finding["cause_status"], "undetermined")
        self.assertTrue(any("trace and topology" in s for s in finding["missing"]))

    def test_unknown_dependency_and_owner_require_review(self):
        rows = generate("D", self.topology)
        topology = deepcopy(self.topology)
        del topology["services"]["syn-edge"]
        finding = self.finding(self.launch("D", rows=rows, topology=topology))
        self.assertEqual(finding["impact"]["unknown_services"], ["syn-edge"])
        self.assertIn("Missing service ownership.", finding["missing"])
        self.assertEqual(finding["runbook"]["id"], "REVIEW-01")

    def test_reference_conflict_quarantined_and_scoped(self):
        rows = generate("F", self.topology)
        log = next(r for r in rows if r["evidence_ref"] == "fixture/F/syn-db/log")
        rows.append({**log, "attributes": {"log.code": "SLOW_QUERY"}})
        run = self.launch("F", rows=rows)
        findings = [self.finding(run, i) for i in (0, 1)]
        db = next(f for f in findings if f["observed"][0]["service"] == "syn-db")
        hr = next(f for f in findings if f["observed"][0]["service"] == "syn-hr")
        self.assertEqual(db["conflicts"], [log["evidence_ref"]])
        self.assertEqual(hr["conflicts"], [])
        self.assertEqual(len(run["quarantine"]), 2)
        self.assertEqual(db["cause_status"], "undetermined")

    def test_conflicting_span_identity(self):
        rows = generate("C", self.topology)
        span = next(r for r in rows if r["evidence_ref"] == "fixture/C/syn-lab/trace")
        rows.append({**span, "evidence_ref": span["evidence_ref"] + "/second",
                     "attributes": {**span["attributes"], "status.code": "OK"}})
        finding = self.finding(self.launch("C", rows=rows))
        self.assertCountEqual(finding["conflicts"], [span["evidence_ref"], span["evidence_ref"] + "/second"])
        self.assertEqual(finding["runbook"]["id"], "REVIEW-01")

    def test_lab_timeout_must_reference_the_failing_span(self):
        rows = generate("C", self.topology)
        span = next(r for r in rows if r["evidence_ref"] == "fixture/C/syn-lab/trace")
        event = next(r for r in rows if r["evidence_ref"] == "fixture/C/syn-lab/event")
        event["span_id"] = "a" * 16
        rows.append({**span, "span_id": event["span_id"], "evidence_ref": span["evidence_ref"] + "/other",
                     "attributes": {**span["attributes"], "status.code": "OK"}})
        finding = self.finding(self.launch("C", rows=rows))
        self.assertEqual(finding["runbook"]["id"], "REVIEW-01")
        self.assertIn("Required observations do not resolve to the same span.", finding["missing"])

    def test_insufficient_simultaneous_cases_stay_separate(self):
        run = self.launch("F")
        findings = [self.finding(run, i) for i in (0, 1)]
        self.assertEqual({f["observed"][0]["service"] for f in findings}, {"syn-hr", "syn-db"})
        self.assertEqual({f["cause_status"] for f in findings}, {"undetermined"})
        self.assertTrue(all(f["missing"] and not f["references"] for f in findings))
        self.assertEqual({f["runbook"]["id"] for f in findings}, {"REVIEW-01"})

    def test_runbook_selection_and_healthy(self):
        for key, expected in [("B", "DB-01"), ("C", "LAB-01"), ("D", "EDGE-01"), ("E", "CASCADE-01")]:
            with self.subTest(scenario=key):
                run = self.launch(key)
                finding = self.finding(run)
                self.assertEqual(finding["cause_status"], "suspected")
                book = finding["runbook"]
                self.assertEqual(book["id"], expected)
                self.assertTrue(all(book[k] for k in ("owner", "steps", "preconditions", "proposed_action",
                                                       "approval_required", "verification", "rollback")))
                self.assertTrue(set(finding["references"]) <= {e["evidence_ref"] for e in run["baseline"]["evidence"]})
        healthy = self.launch("A")
        self.assertEqual(healthy["baseline"]["cases"], [])
        self.assertEqual(healthy["audit"][0]["detail"]["outcome"], "evaluated")

    def test_unapproved_action_rejected_and_logged(self):
        run = self.launch()
        result = self.command(run, "simulate")
        self.assertFalse(result["accepted"])
        self.assertEqual(result["state"], "APPROVAL_REQUIRED")
        self.assertEqual(self.journal.replay(run["run_id"])["audit"][-1]["operation"], "reject")
        with self.assertRaises(PermissionError):
            approval_guard("simulate")

    def test_invalid_approval_and_unsupported_operations(self):
        run = self.launch()
        invalid = [("approve", "sample-edge", {}), ("approve", "sample-db", {"approval_incident": "other"}),
                   ("approve", "shell-command", {}), ("medical-device-operation", "sample-edge", {}),
                   ("simulate", "device-control", {})]
        for op, action, kwargs in invalid:
            self.assertFalse(self.command(run, op, action, **kwargs)["accepted"])
        self.assertFalse(request(self.journal, run["run_id"], "unknown", "approve", "sample-db")["accepted"])
        audit = self.journal.replay(run["run_id"])["audit"]
        self.assertEqual(sum(r["operation"] == "reject" for r in audit), 6)
        self.assertNotIn("APPROVED", [e["state"] for e in audit])

    def test_decline_is_not_authorization(self):
        run = self.launch()
        self.assertEqual(self.command(run, "decline")["decision"], "declined")
        self.assertFalse(self.command(run, "simulate")["accepted"])

    def test_three_successful_simulations_preserve_original_evidence(self):
        for key, action in [("B", "sample-db"), ("C", "sample-lab"), ("D", "sample-edge")]:
            with self.subTest(scenario=key):
                run = self.launch(key)
                self.assertEqual(self.command(run, "approve", action)["state"], "APPROVED")
                self.assertEqual(self.command(run, "simulate", action)["state"], "VERIFIED")
                replay = self.journal.replay(run["run_id"])
                self.assertEqual(replay["baseline"], run["baseline"])
                result = replay["audit"][-1]["detail"]["verification"]
                self.assertEqual(result["detections"], 0)
                post = result["evidence"]
                self.assertEqual(len(post), 4)
                pre = run["baseline"]["evidence"]
                self.assertTrue({e["evidence_ref"] for e in post}.isdisjoint(e["evidence_ref"] for e in pre))
                self.assertGreater(min(e["timestamp"] for e in post), max(e["timestamp"] for e in pre))
                self.assertEqual({e["provenance"] for e in post}, {"synthetic"})

    def test_failed_recovery_and_incomplete_coverage(self):
        run = self.launch()
        self.command(run, "approve")
        self.assertEqual(self.command(run, "simulate", outcome="persist")["state"], "UNRESOLVED")
        result = self.journal.replay(run["run_id"])["audit"][-1]["detail"]["verification"]
        self.assertEqual(result["detections"], 2)
        self.assertEqual(next(x["value"] for x in result["cases"][0]["ledger"] if "value" in x), 840)
        self.assertEqual(verify([], "syn-db", self.topology)["state"], "UNRESOLVED")

    def test_approval_isolated_by_run_and_single_use(self):
        first, second = self.launch(), self.launch()
        self.assertNotEqual(first["run_id"], second["run_id"])
        self.command(first, "approve")
        self.assertFalse(self.command(second, "simulate")["accepted"])
        with ThreadPoolExecutor(max_workers=2) as executor:
            decisions = list(executor.map(lambda _: self.command(first, "simulate"), range(2)))
        self.assertEqual(sum(result["accepted"] for result in decisions), 1)
        self.assertEqual(sum(r["operation"] == "record_result" for r in self.journal.replay(first["run_id"])["audit"]), 1)

    def test_audit_order_timing_and_read_only_replay(self):
        run = self.launch()
        self.command(run, "simulate")
        self.command(run, "approve")
        self.command(run, "simulate")
        persisted = Journal(self.journal.path).replay(run["run_id"])
        audit = persisted["audit"]
        self.assertEqual(list(dict.fromkeys(e["state"] for e in audit if e["state"])),
                         ["DETECTED", "CORRELATED", "INVESTIGATING", "RECOMMENDED", "APPROVAL_REQUIRED",
                          "APPROVED", "SIMULATED_RECOVERY", "VERIFYING", "VERIFIED"])
        self.assertEqual([e["operation"] for e in audit if e["state"] == "INVESTIGATING"],
                         ["investigate", "metrics", "events", "logs", "traces", "dependencies", "ownership", "runbooks"])
        for entry in audit:
            self.assertGreaterEqual(entry["elapsed_ns"], 0)
            self.assertTrue(entry["at"].endswith("+00:00"))
            self.assertTrue({"scope", "returned", "outcome", "next", "provenance"} <= entry["detail"].keys())
        self.assertEqual(persisted, self.journal.replay(run["run_id"]))
        with self.journal.transaction() as db:
            for sql in ("UPDATE audit SET state='VERIFIED'", "DELETE FROM audit", "DELETE FROM runs"):
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(sql)
