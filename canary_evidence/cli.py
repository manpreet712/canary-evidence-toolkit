# SPDX-License-Identifier: Apache-2.0
"""Read-only canary evidence assessment. No network or deployment actions."""

import argparse
import csv
from importlib.resources import files
import json
from pathlib import Path
import sys

from . import __version__
from .counts import _assess_files
from .evaluator import SCHEDULES, compare, evaluate
from .schema import loads, validate

EXITS = {"PROMOTE": 0, "HOLD": 3, "STOP": 4}
SAMPLES = ("promote", "retry", "missing", "budget")


def _read(name):
    return loads(sys.stdin.read() if name == "-" else Path(name).read_text(encoding="utf-8"))


def _sample(name):
    sample = files("canary_evidence") / "samples" / (name + ".json")
    return loads(sample.read_text(encoding="utf-8"))


def _csv_rows(path, names):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, strict=True)
        if next(reader, []) != names.split():
            raise ValueError("expected CSV columns " + names.replace(" ", ","))
        for row in reader:
            if len(row) != len(names.split()):
                raise ValueError(f"wrong CSV field count on line {reader.line_num}")
            item = dict(zip(names.split(), row))
            for field in ("epoch", "failed"):
                if field in item:
                    if field == "failed" and item[field] == "" and "epoch" in item:
                        item[field] = None
                    elif item[field] in ("0", "1"):
                        item[field] = int(item[field])
                    else:
                        raise ValueError(f"invalid {field} on CSV line {reader.line_num}")
            yield item


def _convert(args):
    data = _read(args.config)
    if not isinstance(data, dict) or data.keys() & {"assignments", "observations", "lookups"}:
        raise ValueError("configuration must contain metadata only")
    data["assignments"] = list(_csv_rows(args.assignments, "window id arm route"))
    data["observations"] = list(_csv_rows(args.observations, "window id failed"))
    if args.lookups:
        data["lookups"] = list(_csv_rows(args.lookups, "window id epoch failed"))
    validate(data)
    return data


def _print(value):
    print(json.dumps(value, indent=2, allow_nan=False))


def _summary(rows):
    print(f"{'Schedule':<10}{'Decision':<10}{'Base':>6}{'Guard':>7}   Wider HOLD")
    for r in rows:
        print(f"{r['schedule']:<10}{r['decision']:<10}{r['base_calls']:>6}"
              f"{r['guarded_calls']:>7}   {'yes' if r['wider_hold'] else 'no'}")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="canary-evidence", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="run four packaged, synthetic examples")
    demo.add_argument("--json", action="store_true")
    assess = commands.add_parser("assess", help="print JSON, exit 0 for pass, 3 for hold, 4 for stop")
    assess.add_argument("fixture", help="window JSON file or - for stdin")
    assess.add_argument("--schedule", choices=SCHEDULES, default="retry")
    assess.add_argument("--no-guard", action="store_true", help="continue collecting diagnostic evidence")
    assess.add_argument("--trace", action="store_true", help="include individual request IDs in output")
    counts = commands.add_parser("counts", allow_abbrev=False,
                                 help="assess an exact aggregate window without request IDs")
    counts.add_argument("config", type=Path, nargs="?", help="JSON plan with expected totals")
    counts.add_argument("window", type=Path, nargs="?", help="one CSV row per arm and route")
    counts.add_argument("--sample", action="store_true", help="use packaged synthetic counts")
    counts.add_argument("--json", action="store_true", help="include per-route totals in JSON")
    both = commands.add_parser("compare", help="compare schedules and guard on/off, no IDs")
    both.add_argument("fixture", help="window JSON file or - for stdin")
    both.add_argument("--json", action="store_true")
    convert = commands.add_parser("from-csv", help="validate and print a window containing all input IDs")
    convert.add_argument("config", help="JSON metadata without row arrays")
    convert.add_argument("assignments", type=Path)
    convert.add_argument("observations", type=Path)
    convert.add_argument("--lookups", type=Path)

    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            reports = {name: compare(_sample(name)) for name in SAMPLES}
            if args.json:
                _print(reports)
            else:
                print("Offline replay | Base and Guard count attempted reads.")
                for name, rows in reports.items():
                    print("\n" + name + ".json")
                    _summary(rows)
        elif args.command == "assess":
            result = evaluate(_read(args.fixture), schedule=args.schedule,
                              guard=not args.no_guard, trace=args.trace)
            _print(result)
            return EXITS[result["final"]["decision"]]
        elif args.command == "counts":
            if args.sample:
                if args.config is not None or args.window is not None:
                    counts.error("choose --sample or two local files")
                path = files("canary_evidence") / "samples" / "counts"
                config, window = path / "config.json", path / "window.csv"
            else:
                if args.config is None or args.window is None:
                    counts.error("supply CONFIG WINDOW.csv or --sample")
                config, window = args.config, args.window
            try:
                result = _assess_files(config, window)
            except (OSError, UnicodeError, json.JSONDecodeError, csv.Error, RecursionError):
                print("Cannot read counts. Check the paths, UTF-8 JSON and CSV.", file=sys.stderr)
                return 2
            if args.json:
                _print(result)
            else:
                print("{decision}  excess [{lower}, {upper}]  threshold {threshold}"
                      "  unresolved {unresolved}".format(**result))
            return EXITS[result["decision"]]
        elif args.command == "compare":
            reports = compare(_read(args.fixture))
            if args.json:
                _print(reports)
            else:
                _summary(reports)
        else:
            _print(_convert(args))
    except (OSError, ValueError, csv.Error, RecursionError) as error:
        print(f"Rejected input. {error}", file=sys.stderr)
        return 2
    return 0
