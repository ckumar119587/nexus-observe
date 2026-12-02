"""Acceptance checks against the real loopback HTTP application and temporary SQLite journal."""
from contextlib import closing
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from src.console import Console
from src.economics import DEFAULTS, proposal
from src.investigation.journal import Journal


class ConsoleTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = Console(("127.0.0.1", 0), Journal(Path(temp.name) / "console.sqlite3"))
        thread = Thread(target=self.app.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(self.app.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.app.shutdown)
        self.base = f"http://127.0.0.1:{self.app.server_port}"
        self.session()

    def raw(self, method, path, body=None, headers=None):
        with closing(HTTPConnection("127.0.0.1", self.app.server_port, timeout=8)) as conn:
            conn.request(method, path, body, headers or {})
            res = conn.getresponse()
            content = res.read()
            return res.status, dict(res.getheaders()), json.loads(content) if "application/json" in res.getheader("Content-Type","") else content

    def session(self):
        _, hdr, s = self.raw("GET", "/api/session", headers={"Cookie": getattr(self, "cookie", "")})
        self.cookie = hdr["Set-Cookie"].split(";")[0]
        self.headers = {"Cookie": self.cookie, "Origin": self.base, "Content-Type": "application/json",
                        "X-Nexus-CSRF": s["csrf"], "X-Nexus-Sequence": str(s["sequence"])}

    def post(self, op, data, status=200):
        got, _, result = self.raw("POST", "/api/"+op, json.dumps(data), self.headers)
        self.assertEqual(got, status, result)
        if "sequence" in result:
            self.headers["X-Nexus-Sequence"] = str(result["sequence"])
        return result

    def replay(self, rid, suffix=""):
        code, headers, data = self.raw("GET", "/api/runs/"+rid+suffix, headers=self.headers)
        self.assertEqual(code, 200)
        return headers, data

    def fixture(self, key):
        return self.post("run", {"scenario": key})["run_id"]

    def test_six_live_scenarios_and_simultaneous_identifiers(self):
        for key, (detections, cases) in zip("ABCDEF", [(0,0),(2,1),(2,1),(2,1),(4,1),(2,2)]):
            with self.subTest(key=key):
                rid = self.fixture(key)
                _, data = self.replay(rid)
                self.assertEqual((len(data["evidence"]), data["kpis"]["detections"], len(data["incidents"])),
                                 (44, detections, cases))
                self.assertEqual([data["kpis"][k] for k in ("services","environments","metric","event","log","trace")],
                                 [11,8,11,11,11,11])
                if key == "F":
                    ledger = [c["ledger"][0] for c in data["incidents"]]
                    self.assertEqual(len({e["timestamp"] for e in ledger}), 1)
                    self.assertEqual(len({e["correlation_id"] for e in ledger}), 2)
                for case in data["incidents"]:
                    self.post("investigate", {"run":rid,"incident":case["case_id"]})
                _, after = self.replay(rid)
                expected = {"B":"DB-01","C":"LAB-01","D":"EDGE-01","E":"CASCADE-01","F":"REVIEW-01"}
                for case in after["incidents"]:
                    self.assertEqual(case["finding"]["runbook"]["id"], expected[key])

    def test_clear_and_persistent_recovery_are_independently_verified(self):
        for outcome, state in [("clear","VERIFIED"), ("persist","UNRESOLVED")]:
            rid = self.fixture("B")
            _, original = self.replay(rid)
            case = {"run":rid, "incident":original["incidents"][0]["case_id"]}
            self.post("investigate", case)
            action = {**case, "action":"sample-db"}
            sample = {**action, "outcome":outcome}
            self.post("simulate", sample, 409)
            self.post("decline", action)
            self.post("simulate", sample, 409)
            self.post("approve", action)
            self.post("verify", action, 409)
            self.assertEqual(self.post("simulate", sample)["decision"]["state"], "SIMULATED_RECOVERY")
            self.assertEqual(self.post("verify", action)["decision"]["state"], state)
            self.post("simulate", sample, 409)
            headers, report = self.replay(rid, "/download")
            self.assertIn("attachment;", headers["Content-Disposition"])
            self.assertEqual(original["evidence"], report["evidence"])
            result = report["incidents"][0]["verification"]
            self.assertEqual((len(result["evidence"]), result["detections"]), (4, 0 if outcome=="clear" else 2))
            self.assertEqual(self.replay(rid)[1], report)
            self.assertNotIn("sample", {k for r in report["audit"] for k in r})
            self.assertFalse({"policy","quarantine","csrf"} & report.keys())
            _, scoped = self.replay(rid, "/incidents/"+case["incident"]+"/evidence")
            self.assertTrue(scoped and all(r["provenance"]=="synthetic" for r in scoped))

    def test_approval_cannot_cross_run_or_action(self):
        first, second = self.fixture("B"), self.fixture("B")
        _, run = self.replay(first)
        case = run["incidents"][0]["case_id"]
        for rid in (first,second):
            self.post("investigate", {"run":rid,"incident":case})
        self.post("approve", {"run":first,"incident":case,"action":"sample-edge"}, 409)
        self.post("approve", {"run":first,"incident":case,"action":"sample-db"})
        self.post("simulate", {"run":second,"incident":case,"action":"sample-db","outcome":"clear"}, 409)
        self.post("simulate", {"run":first,"incident":"a"*32,"action":"sample-db","outcome":"clear"}, 409)

    def test_security_and_closed_routes(self):
        for hdr in [{"Host":"external.invalid"},{"Origin":"http://external.invalid"},{"Origin":""},
                    {"X-Nexus-CSRF":"wrong"},{"Cookie":""},{"Content-Type":"text/plain"}]:
            status, headers, _ = self.raw("POST","/api/run",'{"scenario":"A"}',{**self.headers,**hdr})
            self.assertIn(status, (403,415))
            self.assertNotIn("Access-Control-Allow-Origin",headers)
        _, first_headers, _ = self.raw("GET","/api/session")
        other = first_headers["Set-Cookie"].split(";")[0]
        self.assertEqual(self.raw("POST","/api/run",'{"scenario":"A"}',{**self.headers,"Cookie":other})[0],403)
        self.assertEqual(self.raw("GET","/config/topology.json",headers=self.headers)[0],404)
        self.assertEqual(self.raw("GET","/api/run",headers=self.headers)[0],404)
        self.assertEqual(self.raw("GET","/api/runs")[0],403)
        self.assertEqual(self.raw("POST","/api/run","x"*4097,self.headers)[0],413)
        self.assertEqual(self.raw("POST","/api/run",'{"scenario":"A","scenario":"B"}',self.headers)[0],400)
        self.post("run", {"scenario":"Z"},400)
        self.session()
        self.post("run", {"scenario":"A","path":"x"},400)

    def test_duplicate_requests_and_busy_gate(self):
        original = dict(self.headers)
        self.fixture("A")
        self.assertEqual(self.raw("POST","/api/run",'{"scenario":"A"}',original)[0],409)
        with self.app.mutation:
            self.post("run", {"scenario":"B"},409)
        _, _, runs = self.raw("GET","/api/runs",headers=self.headers)
        self.assertEqual(len(runs),1)

    def test_economic_default_outputs_and_invalid_assumptions(self):
        v = self.post("calculate", DEFAULTS)
        for key, amount in {"mttr_pct":37.5,"downtime_benefit":1800000,"tool_benefit":300000,
                            "capacity_value":200000,"gross_benefit":2100000,"net_benefit":1450000,
                            "opportunity":1425700,"recurring":240000,"delivery_cost":997990,"gross_profit":427710}.items():
            self.assertEqual(v[key], amount)
        self.assertAlmostEqual(v["npv"],3255935.39,places=2)
        self.assertAlmostEqual(v["payback_months"],2.90,places=2)
        self.assertAlmostEqual(proposal()["price"],185714.29,places=2)
        for changes in ({"margin":100},{"years":1.5},{"target":7},{"baseline":0},{"land":-1},{"discount":True}):
            self.post("calculate", {**DEFAULTS, **changes},400)
        self.assertIsNone(self.post("calculate", {**DEFAULTS,"operating":2500000})["payback_months"])
