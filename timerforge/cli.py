"""Command line entry point for timerforge."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from timerforge.render import render_service, render_timer, write_units
from timerforge.spec import SpecError, load_spec


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="timerforge",
        description="Render a systemd service and timer pair from a job spec.",
    )
    parser.add_argument("spec", help="path to the job .ini file")
    parser.add_argument(
        "--out",
        default="units",
        help="directory that receives the unit files (default: units)",
    )
    parser.add_argument(
        "--stdout",
        action="store_true",
        help="print both units instead of writing them",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        job = load_spec(args.spec)
    except SpecError as exc:
        print(f"timerforge: {exc}", file=sys.stderr)
        return 2
    if args.stdout:
        sys.stdout.write(render_service(job))
        sys.stdout.write(render_timer(job))
        return 0
    paths = write_units(job, Path(args.out))
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
