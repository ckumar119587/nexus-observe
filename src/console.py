"""Loopback HTTP transport for the independent NEXUS executive demonstrator."""
import argparse
from collections import Counter
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
from threading import Lock
from time import monotonic

from src.economics import DEFAULTS, calculate, proposal
from src.investigation.journal import Journal
from src.investigation.operations import request, start
from src.investigation.recovery import ACTIONS
from src.telemetry.fixtures import SCENARIOS

ROOT = Path(__file__).resolve().parents[1]
ASSETS = {"/": ("index.html", "text/html"), "/console.js": ("console.js", "text/javascript"),
          "/console.css": ("console.css", "text/css"), "/system.svg": ("system.svg", "image/svg+xml")}
RUN_PATH = re.compile(r"/api/runs/([a-f0-9]{32})(/download)?")
IDENTITY = re.compile(r"[a-f0-9]{32}")
ACTIONS_API = {"/api/investigate", "/api/approve", "/api/decline", "/api/simulate", "/api/verify"}


def presentation(run):
    """Project trusted generated records. Omit raw fixture payloads, policy and quarantine."""
    base = run["baseline"]
    audit, incidents = [], []
    for row in run["audit"]:
        d = row["detail"]
        audit.append({"incident": row["incident"], "at": row["at"], "elapsed_ns": row["elapsed_ns"],
                      "operation": row["operation"], "state": row["state"], "scope": d["scope"],
                      "returned": d["returned"], "outcome": d["outcome"], "next": d["next"],
                      "provenance": d["provenance"]})
    for case in base["cases"]:
        records = [r for r in run["audit"] if r["incident"] == case["case_id"]]
        details = {r["operation"]: r["detail"] for r in records}
        incidents.append({**case, "state": records[-1]["state"],
                          "finding": details.get("assess", {}).get("investigation"),
                          "verification": details.get("record_result", {}).get("verification")})
    return {"run_id": run["run_id"], "scenario": run["scenario"], "started_at": run["started_at"],
            "provenance": "synthetic", "topology": run["topology"], "evidence": base["evidence"],
            "incidents": incidents, "audit": audit, "kpis": {"services": len({e["component"] for e in base["evidence"]}),
            "environments": len(base["platforms"]), **base["signals"], "detections": base["detections"],
            "incidents": len(incidents), "states": dict(Counter(c["state"] for c in incidents)),
            "execution_ms": sum(r["elapsed_ns"] for r in audit) / 1e6}}


def strict_object(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate fields")
    return data


class Fault(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


class Console(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, journal=None):
        super().__init__(address, Handler)
        port = self.server_address[1]
        self.hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        self.sessions, self.guard, self.mutation = {}, Lock(), Lock()
        self.journal = journal or Journal(ROOT / "data/generated/console.sqlite3")

    def session(self, sid, create=False):
        with self.guard:
            now = monotonic()
            for key in list(self.sessions):
                if self.sessions[key]["expires"] <= now:
                    del self.sessions[key]
            if sid not in self.sessions:
                if not create:
                    raise Fault(403, "Refresh the page to start a local session.")
                if len(self.sessions) >= 128:
                    raise Fault(429, "Local session limit reached.")
                sid = secrets.token_hex(24)
                self.sessions[sid] = {"csrf": secrets.token_hex(32), "sequence": 0}
            session = self.sessions[sid]
            session["expires"] = now + 3600
            return sid, session


class Handler(BaseHTTPRequestHandler):
    server_version = "Nexus"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def log_message(self, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        self.reply(code, {"error": "HTTP request rejected."})

    def reply(self, status, value, media="application/json", headers=()):
        content = value if isinstance(value, bytes) else json.dumps(value, allow_nan=False).encode()
        self.send_response(status)
        for key, val in [("Content-Type", media + "; charset=utf-8"), ("Content-Length", str(len(content))),
                         ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                         ("Referrer-Policy", "no-referrer"), ("X-Frame-Options", "DENY"),
                         ("Content-Security-Policy", "default-src 'self'; object-src 'none'; base-uri 'none'; "
                          "frame-ancestors 'none'; form-action 'none'; connect-src 'self'"), *headers]:
            self.send_header(key, val)
        self.end_headers()
        self.wfile.write(content)

    def dispatch(self):
        try:
            host = self.headers.get("Host", "")
            if self.headers.get_all("Host") != [host] or host not in self.server.hosts:
                raise Fault(403, "Host rejected.")
            origins = self.headers.get_all("Origin", [])
            if (origins or self.command == "POST") and origins != ["http://" + host]:
                raise Fault(403, "Origin rejected.")
            if self.command == "GET":
                self.read_route()
            else:
                self.post_route()
        except Fault as err:
            self.reply(err.status, {"error": err.message})
        except (ValueError, TypeError, RecursionError, OverflowError):
            self.reply(400, {"error": "Invalid request fields or assumptions."})
        except KeyError:
            self.reply(404, {"error": "Record unavailable."})
        except (sqlite3.Error, OSError):
            self.reply(503, {"error": "Local service unavailable."})

    do_GET = do_POST = dispatch

    def session(self, create=False):
        cookie = self.headers.get("Cookie", "")
        match = re.search(r"(?:^|;\s*)nexus_session=([0-9a-f]{48})(?:;|$)", cookie)
        return self.server.session(match[1] if match else "", create)

    def read_route(self):
        if self.path in ASSETS:
            name, media = ASSETS[self.path]
            self.reply(200, (ROOT / "web" / name).read_bytes(), media)
            return
        if self.path == "/api/session":
            sid, session = self.session(True)
            self.reply(200, {"csrf": session["csrf"], "sequence": session["sequence"],
                             "scenarios": {k: v[0] for k, v in SCENARIOS.items()}, "defaults": DEFAULTS,
                             "models": calculate(DEFAULTS), "proposal": proposal()},
                       headers=[("Set-Cookie", f"nexus_session={sid}; HttpOnly; SameSite=Strict; Path=/")])
            return
        self.session()
        journal = self.server.journal
        if self.path == "/api/runs":
            runs = []
            if journal.path.exists():
                with closing(sqlite3.connect(journal.path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
                    runs = [{"run_id": rid, "scenario": s, "at": at} for rid, s, at in db.execute(
                        "SELECT id, scenario, started_at FROM runs ORDER BY started_at DESC LIMIT 40")]
            self.reply(200, runs)
            return
        match = RUN_PATH.fullmatch(self.path)
        scoped = re.fullmatch(r"/api/runs/([a-f0-9]{32})/incidents/([a-f0-9]{32})/evidence", self.path)
        if scoped and journal.path.exists():
            run = journal.replay(scoped[1])
            if not any(c["case_id"] == scoped[2] for c in run["baseline"]["cases"]):
                raise Fault(404, "Incident unavailable.")
            refs = {item["evidence_ref"] for record in run["audit"] if record["incident"] == scoped[2]
                    and record["operation"] in ("metrics", "events", "logs", "traces")
                    for item in record["detail"]["returned"]}
            self.reply(200, [e for e in run["baseline"]["evidence"] if e["evidence_ref"] in refs])
            return
        if not match or not journal.path.exists():
            raise Fault(404, "Record unavailable.")
        report = presentation(journal.replay(match[1]))
        headers = [("Content-Disposition", f'attachment; filename="nexus-{match[1]}.json"')] if match[2] else []
        self.reply(200, report, headers=headers)

    def post_route(self):
        if self.path not in ACTIONS_API | {"/api/run", "/api/calculate"}:
            raise Fault(404, "Unknown operation.")
        _, session = self.session()
        if self.headers.get_all("X-Nexus-CSRF") != [session["csrf"]]:
            raise Fault(403, "Session token rejected.")
        lengths = self.headers.get_all("Content-Length", [])
        if self.headers.get("Transfer-Encoding") or len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,8}", lengths[0]):
            raise Fault(400, "Invalid request length.")
        size = int(lengths[0])
        if size > 4096:
            raise Fault(413, "Request too large.")
        if self.headers.get_all("Content-Type") != ["application/json"]:
            raise Fault(415, "JSON required.")
        data = json.loads(self.rfile.read(size).decode("utf-8"), object_pairs_hook=strict_object)
        if not isinstance(data, dict):
            raise ValueError()
        if self.path == "/api/calculate":
            self.reply(200, calculate(data))
            return
        if not self.server.mutation.acquire(blocking=False):
            raise Fault(409, "A mutation is already in progress.")
        try:
            if self.headers.get_all("X-Nexus-Sequence") != [str(session["sequence"])]:
                raise Fault(409, "Request already consumed. Refresh the session.")
            session["sequence"] += 1
            journal = self.server.journal
            if self.path == "/api/run":
                if data.keys() != {"scenario"} or not isinstance(data["scenario"], str) or data["scenario"] not in SCENARIOS:
                    raise ValueError()
                rid = start(journal, data["scenario"], staged=True)
                decision = {"accepted": True}
            else:
                op = self.path[5:]
                expected = {"run", "incident"}
                if op != "investigate":
                    expected.add("action")
                if op == "simulate":
                    expected.add("outcome")
                if data.keys() != expected or not all(isinstance(v, str) for v in data.values()):
                    raise ValueError()
                rid, incident = data["run"], data["incident"]
                if not IDENTITY.fullmatch(rid) or not IDENTITY.fullmatch(incident):
                    raise ValueError()
                if op != "investigate" and data["action"] not in ACTIONS:
                    raise ValueError()
                if op == "simulate" and data["outcome"] not in ("clear", "persist"):
                    raise ValueError()
                if not journal.path.exists():
                    raise Fault(404, "Record unavailable.")
                decision = request(journal, rid, incident, op, data.get("action"), staged=True,
                                   approval_incident=incident, outcome=data.get("outcome", "clear"))
            self.reply(200 if decision["accepted"] else 409, {"run_id": rid, "decision": decision,
                                                             "sequence": session["sequence"]})
        finally:
            self.server.mutation.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8093)
    args = parser.parse_args()
    host = "0.0.0.0" if os.environ.get("NEXUS_CONTAINER") == "1" else "127.0.0.1"
    with Console((host, args.port)) as server:
        print(f"NEXUS OBSERVE at http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
