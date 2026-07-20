"""CLI entry point.

  python -m src.cli validate examples/tickets/CAMP-101.json
  python -m src.cli build    examples/tickets/CAMP-101.json
  python -m src.cli list-patterns | list-markets
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

from .knowledge import KnowledgeLayer
from .readiness import parse_ticket, run_readiness
from .builder import build_journey

OK, BAD = "\u2713", "\u2717"


def _print_report(report) -> None:
    print(f"\nReadiness — {report.ticket_key}")
    for c in report.checks:
        print(f"  [{OK if c.passed else BAD}] {c.gate:<18} {c.detail}")
    print(f"  => {'READY' if report.ready else 'NOT READY — returned to requester'}\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="journey-orchestrator")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("validate", "build"):
        p = sub.add_parser(name)
        p.add_argument("ticket")
        if name == "build":
            p.add_argument("--out", default="output")
    sub.add_parser("list-patterns")
    sub.add_parser("list-markets")
    args = ap.parse_args(argv)

    kl = KnowledgeLayer()

    if args.cmd == "list-patterns":
        for k, v in kl.patterns.items():
            print(f"{k:<16} {v['description']}")
        return 0
    if args.cmd == "list-markets":
        for k, v in kl.markets.items():
            print(f"{k}  {v['display']:<14} channels={','.join(v['allowed_channels'])}")
        return 0

    ticket = parse_ticket(args.ticket)
    report = run_readiness(ticket, kl)
    _print_report(report)
    if args.cmd == "validate":
        return 0 if report.ready else 1
    if not report.ready:
        return 1

    journey = build_journey(ticket, kl)
    out_dir = Path(args.out); out_dir.mkdir(exist_ok=True)
    out_path = out_dir / f"{journey.name}.json"
    out_path.write_text(json.dumps(journey.to_dict(), indent=2), encoding="utf-8")
    print(f"Draft journey written: {out_path}")
    print(f"  nodes: {len(journey.nodes)}  status: {journey.status}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
