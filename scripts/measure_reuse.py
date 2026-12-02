"""Read-only inventory comparing local top-level runtime definitions to the frozen source."""
import argparse
import ast
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TAG = "voyage360-v1.0.0"
COMMIT = "d3945b56b9b50757826ce9c9b0ace5e6c6874b4c"
# Adaptation is a reviewed lineage attribution. Only AST equality is mechanically provable.
EVENTS = "src/operational_events.py"
LINEAGE = {
    "src/drio/operational_events.py": {
        "identifier": (EVENTS, "identifier"), "digest": (EVENTS, "digest"), "utc": (EVENTS, "utc"),
        "Event": (EVENTS, "Event"), "event": (EVENTS, "event"), "Case": (EVENTS, "Case"),
        "deduplicate": (EVENTS, "correlate"), "correlate": (EVENTS, "correlate"),
    },
    "src/drio/topology.py": {"impact": ("src/investigation.py", "impact")},
    "src/drio/investigation.py": {name: ("src/investigation.py", name)
                                  for name in ("investigate", "approval_guard")},
}
PHASE_ONE = {"src/demo.py", "src/telemetry/fixtures.py", "src/telemetry/contract.py",
             "src/drio/topology.py", "src/drio/operational_events.py", "src/correlation/pipeline.py"}


def definitions(source):
    return {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(source).body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, default=ROOT.parent / "voyage360")
    parser.add_argument("--scope", choices=("phase1", "phase2", "current"), default="current")
    args = parser.parse_args()
    ref = args.reference.resolve()
    git = ["git", "--no-optional-locks", "-c", f"safe.directory={ref.as_posix()}", "-C", str(ref)]
    def read(*args):
        return subprocess.check_output([*git, *args], encoding="utf-8")
    if read("rev-parse", TAG + "^{commit}").strip() != COMMIT:
        raise SystemExit("Reference tag differs from documented commit")
    sources = {path: definitions(read("show", COMMIT + ":" + path))
               for path in (EVENTS, "src/investigation.py")}
    counts = {"exact": 0, "adapted": 0, "new": 0}
    for path in sorted((ROOT / "src").rglob("*.py")):
        relative = path.relative_to(ROOT).as_posix()
        if args.scope == "phase1" and relative not in PHASE_ONE:
            continue
        local = definitions(path.read_text(encoding="utf-8"))
        if args.scope == "phase2":
            if relative in {"src/console.py", "src/economics.py"}:
                continue
            if relative == "src/investigation/operations.py":
                local = {name: local[name] for name in ("start", "request")}
        mapping = LINEAGE.get(relative, {})
        if not mapping.keys() <= local.keys():
            raise SystemExit(f"Missing mapped definition in {relative}")
        for name, body in local.items():
            category = "new"
            if name in mapping:
                source, original = mapping[name]
                category = "exact" if body == sources[source][original] else "adapted"
            counts[category] += 1
            print(f"{category:7} {relative}::{name}")
    print(f"Total {sum(counts.values())} | exact {counts['exact']} | adapted {counts['adapted']} | new {counts['new']}")


if __name__ == "__main__":
    main()
