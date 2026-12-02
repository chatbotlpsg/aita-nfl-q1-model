import argparse
import json
from pathlib import Path
from . import __version__
from .core import TEAMS, demo_simulate
from .handoff import export_demo


def main():
    parser = argparse.ArgumentParser(description="AITA NFL Q1 research foundation")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("teams", help="Print the 32 canonical NFL team codes")
    demo = sub.add_parser("demo", help="Run a synthetic, non-actionable smoke test")
    demo.add_argument("--sims", type=int, default=500_000)
    demo.add_argument("--seed", type=int, default=42)
    demo.add_argument("--handoff", type=Path)
    args = parser.parse_args()
    if args.command == "teams":
        print(json.dumps({"count": len(TEAMS), "teams": TEAMS}, indent=2))
    elif args.command == "demo":
        result = demo_simulate(args.sims, args.seed)
        if args.handoff:
            export_demo(result, args.handoff)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
