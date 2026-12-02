"""Local Phase 2 CLI. Explicit approval applies only to the named synthetic sample action."""
import argparse
import json

from src.investigation.journal import Journal
from src.investigation.operations import request, start
from src.telemetry.fixtures import SCENARIOS


def summary(run):
    incidents = []
    for case in run["baseline"]["cases"]:
        rows = [e for e in run["audit"] if e["incident"] == case["case_id"]]
        finding = next(e["detail"]["investigation"] for e in rows if e["operation"] == "assess")
        incidents.append({"incident": case["case_id"], "state": rows[-1]["state"],
                          "runbook": finding["runbook"]["id"], "action": finding["runbook"]["action_id"],
                          "hypothesis": finding["hypothesis"], "cause_status": finding["cause_status"],
                          "observed": [e["evidence_ref"] for e in case["ledger"]],
                          "trace": [{"operation": e["operation"], "state": e["state"],
                                     "outcome": e["detail"]["outcome"]} for e in rows]})
    return {"run_id": run["run_id"], "scenario": run["scenario"], "domain": "isolated-synthetic-fixture",
            "started_at": run["started_at"], "incident_count": len(incidents), "incidents": incidents}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("scenario", choices=SCENARIOS)
    run.add_argument("--approve-synthetic", metavar="ACTION", help="explicit demo decision for a single incident")
    run.add_argument("--outcome", choices=("clear", "persist"), default="clear")
    replay = commands.add_parser("replay")
    replay.add_argument("run_id")
    for op in ("approve", "decline", "simulate"):
        step = commands.add_parser(op)
        step.add_argument("run_id")
        step.add_argument("incident")
        step.add_argument("action")
        if op == "simulate":
            step.add_argument("--outcome", choices=("clear", "persist"), default="clear")
    args = parser.parse_args()
    journal = Journal()
    if args.command == "replay":
        result = journal.replay(args.run_id)
    elif args.command == "run":
        rid = start(journal, args.scenario)
        result = summary(journal.replay(rid))
        if args.approve_synthetic is not None:
            if len(result["incidents"]) != 1:
                parser.exit(2, f"Run {rid} requires a decision for a single named incident.\n")
            incident = result["incidents"][0]["incident"]
            action = args.approve_synthetic
            request(journal, rid, incident, "simulate", action)
            decision = request(journal, rid, incident, "approve", action, approval_incident=incident)
            if decision["accepted"]:
                request(journal, rid, incident, "simulate", action, outcome=args.outcome)
            result = summary(journal.replay(rid))
            if not decision["accepted"]:
                print(json.dumps(result, indent=2))
                parser.exit(2, "Approval rejected.\n")
    else:
        result = request(journal, args.run_id, args.incident, args.command, args.action,
                         outcome=getattr(args, "outcome", "clear"), approval_incident=args.incident)
        if not result["accepted"]:
            print(json.dumps(result, indent=2))
            parser.exit(2)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
