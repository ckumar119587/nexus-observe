"""Run the offline foundation from the repository root with python -m src.demo."""
import argparse
import json

from src.correlation.pipeline import analyze
from src.telemetry.fixtures import SCENARIOS, generate, load_topology


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=SCENARIOS, help="one fixture (default: all six)")
    parser.add_argument("--detail", action="store_true", help="include raw MELT and canonical evidence")
    args = parser.parse_args()
    topology = load_topology()
    results = {}
    for key in ([args.scenario] if args.scenario else SCENARIOS):
        results[key] = {"name": SCENARIOS[key][0], **analyze(generate(key, topology), topology, args.detail)}
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
