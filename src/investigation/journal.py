"""Transactional, append-only local evidence. Each command acquires a SQLite write lock."""
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from time import perf_counter_ns

DEFAULT_DB = Path(__file__).resolve().parents[2] / "data/generated/operations.sqlite3"
STEPS = {
    None: {"DETECTED"}, "DETECTED": {"CORRELATED"}, "CORRELATED": {"INVESTIGATING"},
    "INVESTIGATING": {"RECOMMENDED"}, "RECOMMENDED": {"APPROVAL_REQUIRED"},
    "APPROVAL_REQUIRED": {"APPROVED"}, "APPROVED": {"SIMULATED_RECOVERY"},
    "SIMULATED_RECOVERY": {"VERIFYING"}, "VERIFYING": {"VERIFIED", "UNRESOLVED"},
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class Journal:
    def __init__(self, path=DEFAULT_DB):
        self.path = Path(path)

    @contextmanager
    def transaction(self, initialize=False):
        if initialize:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        uri = self.path.resolve().as_uri() + ("?mode=rwc" if initialize else "?mode=rw")
        with closing(sqlite3.connect(uri, uri=True, timeout=10)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            if initialize:
                db.executescript("""
                    CREATE TABLE IF NOT EXISTS runs (
                        id TEXT PRIMARY KEY, scenario TEXT NOT NULL, started_at TEXT NOT NULL, snapshot TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS audit (
                        seq INTEGER PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(id), incident TEXT,
                        at TEXT NOT NULL, elapsed_ns INTEGER NOT NULL, state TEXT, operation TEXT NOT NULL,
                        detail TEXT NOT NULL);
                    CREATE INDEX IF NOT EXISTS incidents ON audit(run_id, incident, seq);
                """)
                for table in ("runs", "audit"):
                    for op in ("UPDATE", "DELETE"):
                        db.execute(f"""CREATE TRIGGER IF NOT EXISTS immutable_{table}_{op} BEFORE {op} ON {table}
                                    BEGIN SELECT RAISE(ABORT, 'append-only evidence'); END""")
            with db:
                db.execute("BEGIN IMMEDIATE")
                yield db

    def replay(self, run_id):
        uri = self.path.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN")
            run = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
            if run is None:
                raise KeyError("Unknown run")
            audit = []
            for row in db.execute("SELECT * FROM audit WHERE run_id=? ORDER BY seq", (run_id,)):
                audit.append({**dict(row), "detail": json.loads(row["detail"])})
            return {"run_id": run_id, "scenario": run["scenario"], "started_at": run["started_at"],
                    **json.loads(run["snapshot"]), "audit": audit}


class Trail:
    def __init__(self, db, run_id, incident, started=None):
        self.db, self.run_id, self.incident = db, run_id, incident
        self.tick = perf_counter_ns() if started is None else started
        last = db.execute("SELECT state FROM audit WHERE run_id=? AND incident IS ? AND state IS NOT NULL "
                          "ORDER BY seq DESC LIMIT 1", (run_id, incident)).fetchone()
        self.state = last["state"] if last else None

    def append(self, operation, scope, returned, outcome, next_action, state=None, **extra):
        if state is not None and state not in STEPS.get(self.state, set()):
            raise ValueError("Invalid incident lifecycle transition")
        self.state = state or self.state
        detail = {"scope": scope, "returned": returned, "outcome": outcome, "next": next_action,
                  "provenance": "synthetic", **extra}
        end = perf_counter_ns()
        self.db.execute("INSERT INTO audit(run_id,incident,at,elapsed_ns,state,operation,detail) "
                        "VALUES(?,?,?,?,?,?,?)", (self.run_id, self.incident, now(), end - self.tick,
                        self.state, operation, json.dumps(detail, allow_nan=False)))
        self.tick = end
