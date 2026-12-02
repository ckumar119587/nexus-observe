"""Deterministic investigation stages and transactionally scoped synthetic approvals."""
from dataclasses import asdict
import json
from time import perf_counter_ns
from uuid import uuid4

from src.correlation.pipeline import analyze
from src.drio.investigation import investigate
from src.investigation.journal import Trail, now
from src.investigation.recovery import ACTIONS, DOMAIN, permitted, post_batch, verify
from src.investigation.tools import EvidenceTools
from src.telemetry.contract import normalize
from src.telemetry.fixtures import CONFIG, generate, load_topology


def start(journal, scenario, *, rows=None, topology=None, staged=False):
    started_at, tick = now(), perf_counter_ns()
    topology = load_topology() if topology is None else topology
    policy = json.loads(CONFIG.with_name("investigation.json").read_text(encoding="utf-8"))
    if len(topology["services"]) > 32 or len(topology["dependencies"]) > 32 or any(
            len(deps) > 32 for deps in topology["dependencies"].values()):
        raise ValueError("Topology exceeds investigation limits")
    rows = generate(scenario, topology) if rows is None else rows
    if len(rows) > 128:
        raise ValueError("Batch exceeds investigation limit")
    report = analyze(rows, topology, detail=True)
    report.pop("observations")
    conflicts = {tuple(key) for key in report["conflicting_references"]}
    quarantine = [asdict(normalize(r)) for r in rows if (r["source"], r["evidence_ref"]) in conflicts]
    snapshot = {"provenance": "synthetic", "baseline": report, "quarantine": quarantine, "topology": topology}
    if staged:
        snapshot["policy"] = policy
    run_id = uuid4().hex
    with journal.transaction(initialize=True) as db:
        db.execute("INSERT INTO runs VALUES(?,?,?,?)", (run_id, scenario, started_at, json.dumps(snapshot)))
        Trail(db, run_id, None, tick).append("detect_batch", {"scenario": scenario}, report["detections"],
                                             "evaluated", "investigate_cases" if report["cases"] else "complete")
        for case in report["cases"]:
            incident = case["case_id"]
            trail = Trail(db, run_id, incident)
            scope = {"run_id": run_id, "incident": incident}
            trail.append("detect", scope, case["ledger"], "symptoms observed", "correlate", "DETECTED")
            trail.append("correlate", scope, case["basis"], "case formed", "investigate", "CORRELATED")
            if not staged:
                assess(trail, scope, case, snapshot, policy)
    return run_id


def assess(trail, scope, case, snapshot, policy):
    report, topology = snapshot["baseline"], snapshot["topology"]
    incident, quarantine = case["case_id"], snapshot["quarantine"]
    other_refs = {entry["evidence_ref"] for other in report["cases"] if other["case_id"] != incident
                  for entry in other["ledger"]}
    tools = EvidenceTools(case, report["evidence"], topology, policy["runbooks"], other_refs)
    trail.append("investigate", scope, [], "scoped retrieval", "metrics", "INVESTIGATING")
    finding = investigate(case, tools, policy, quarantine, trail.append)
    book = finding["runbook"]
    executable = permitted(book, book["action_id"])
    next_action = "request_approval" if executable else "owner_review"
    trail.append("assess", scope, finding["references"], finding["hypothesis"], next_action,
                 "RECOMMENDED", investigation=finding)
    if executable:
        trail.append("request_approval", scope, book["id"], "operator decision pending",
                     "approve_or_decline", "APPROVAL_REQUIRED", action=book["action_id"])


def request(journal, run_id, incident, operation, action, *, outcome="clear", approval_incident=None, staged=False):
    """Persist every decision on an existing run, including rejected requests, before returning."""
    with journal.transaction() as db:
        run = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if run is None:
            raise KeyError("Unknown run")
        snapshot = json.loads(run["snapshot"])
        cases = {c["case_id"]: c for c in snapshot["baseline"]["cases"]}
        trail = Trail(db, run_id, incident if incident in cases else None)
        scope = {"run_id": run_id, "incident": incident if incident in cases else None,
                 "action": action if action in ACTIONS else None, "domain": DOMAIN}
        next_action = {"CORRELATED": "investigate", "SIMULATED_RECOVERY": "verify",
                       "APPROVAL_REQUIRED": "approve_or_decline", "APPROVED": "simulate",
                       "RECOMMENDED": "owner_review"}.get(trail.state, "none")
        def reject(reason):
            trail.append("reject", scope, [], reason, next_action,
                         requested=operation if operation in ("approve", "simulate", "decline", "investigate", "verify") else "unsupported")
            return {"accepted": False, "reason": reason, "state": trail.state}
        if incident not in cases:
            return reject("Unknown incident for this run")
        if operation == "investigate" and trail.state == "CORRELATED" and "policy" in snapshot:
            assess(trail, scope, cases[incident], snapshot, snapshot["policy"])
            return {"accepted": True, "state": trail.state}
        if operation not in ("approve", "simulate", "verify", "decline") or action not in ACTIONS:
            return reject("Operation or action outside the simulation allowlist")
        row = db.execute("SELECT detail FROM audit WHERE run_id=? AND incident=? AND operation='assess'",
                         (run_id, incident)).fetchone()
        if row is None:
            return reject("Investigate the incident first")
        book = json.loads(row["detail"])["investigation"]["runbook"]
        if not permitted(book, action):
            return reject("Action differs from the recommended simulation")
        if operation in ("approve", "decline"):
            if approval_incident != incident or trail.state != "APPROVAL_REQUIRED":
                return reject("Decision scope or incident state mismatch")
            if operation == "decline":
                trail.append("decline", scope, [], "operator declined", "await_new_decision")
                return {"accepted": True, "state": trail.state, "decision": "declined"}
            trail.append("approve", scope, [], "explicit synthetic operator approval", "simulate",
                         "APPROVED", decision="approved")
            return {"accepted": True, "state": trail.state}
        if operation == "verify":
            if trail.state != "SIMULATED_RECOVERY":
                return reject("A new synthetic batch is required")
            sample = db.execute("SELECT detail FROM audit WHERE run_id=? AND incident=? AND operation='simulate'",
                                (run_id, incident)).fetchone()
            detail = json.loads(sample["detail"])
            if detail["scope"] != scope:
                return reject("Sample scope mismatch")
            return finish_verification(trail, scope, detail["sample"], action, snapshot["topology"])
        if trail.state != "APPROVED":
            return reject("A current incident-specific approval is required")
        approval = db.execute("SELECT detail FROM audit WHERE run_id=? AND incident=? AND operation='approve' "
                              "ORDER BY seq DESC LIMIT 1", (run_id, incident)).fetchone()
        if not approval or json.loads(approval["detail"])["scope"] != scope:
            return reject("Approval does not match this run, incident and action")
        if outcome not in ("clear", "persist"):
            return reject("Unsupported simulation outcome")
        rows = post_batch(run_id, cases[incident], run["scenario"], action, outcome, snapshot["topology"])
        trail.append("simulate", scope, [r["evidence_ref"] for r in rows], "separate synthetic batch generated",
                     "verify", "SIMULATED_RECOVERY", fixture=outcome, **({"sample": rows} if staged else {}))
        if staged:
            return {"accepted": True, "state": trail.state}
        return finish_verification(trail, scope, rows, action, snapshot["topology"])


def finish_verification(trail, scope, rows, action, topology):
    trail.append("verify", scope, [], "evaluate post-action MELT with Phase 1 detector",
                 "record_result", "VERIFYING")
    result = verify(rows, ACTIONS[action][1], topology)
    trail.append("record_result", scope, [e["evidence_ref"] for e in result["evidence"]],
                 result["state"], "complete" if result["state"] == "VERIFIED" else "owner_review",
                 result["state"], verification=result)
    return {"accepted": True, "state": trail.state, "detections": result["detections"]}
