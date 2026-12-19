# SPDX-License-Identifier: Apache-2.0
"""Write a JUnit test for one offline canary comparison. No deployment actions."""

import argparse
import csv
from pathlib import Path
import sys
from time import perf_counter
import xml.etree.ElementTree as ET

from . import assess_csv, evaluate, loads
from .cli import EXITS, SAMPLES, _sample

# Only fixed labels and messages cross the reporting boundary.
RESULTS = {
    "PROMOTE": (None, "PROMOTE. This comparison meets the limit. Deployment requires separate approval."),
    "HOLD": ("skipped", "HOLD. Missing outcomes could change the decision. Review the evidence."),
    "STOP": ("failure", "STOP. Even the lowest possible excess failure rate exceeds the limit."),
    "INVALID": ("error", "No verdict. Check the window, assignment counts and labels locally."),
}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse may include unrecognized argument values in its diagnostic.
        self.exit(2, "Use WINDOW.json, --sample NAME or --counts CONFIG WINDOW.csv with --junit NEW.xml.\n")


def _message(decision, synthetic):
    return ("Synthetic sample. " if synthetic else "") + RESULTS[decision][1]


def report(decision, duration, *, synthetic=False):
    tag = RESULTS[decision][0]
    message = _message(decision, synthetic)
    totals = dict(tests="1", time=f"{duration:.6f}", failures=str(int(tag == "failure")),
                  errors=str(int(tag == "error")), skipped=str(int(tag == "skipped")))
    root = ET.Element("testsuites", **totals)
    suite = ET.SubElement(root, "testsuite", name="CanaryEvidence", **totals)
    case = ET.SubElement(suite, "testcase", classname="CanaryEvidence",
                         name="Candidate excess failure rate stays within the limit",
                         file="examples/ci/junit.py", time=totals["time"])
    if tag:
        ET.SubElement(case, tag, message=message).text = message
    else:
        ET.SubElement(case, "system-out").text = message
    return ET.ElementTree(root)


def main(argv=None):
    parser = Parser(prog="canary-evidence-junit", description=__doc__, allow_abbrev=False)
    parser.add_argument("window", type=Path, nargs="?", help="sealed JSON window or CSV with --counts")
    parser.add_argument("--counts", type=Path, metavar="CONFIG", help="assess aggregate CSV with a JSON config")
    parser.add_argument("--sample", choices=SAMPLES, help="run one bundled synthetic window")
    parser.add_argument("--junit", type=Path, required=True, help="new .xml file in an existing directory")
    args = parser.parse_args(argv)
    if args.sample is not None:
        if args.window is not None or args.counts is not None:
            parser.error("sample and local inputs are mutually exclusive")
    elif args.window is None:
        parser.error("missing window")
    if args.junit.suffix != ".xml" or args.junit in (args.window, args.counts):
        parser.error("invalid report path")

    started = perf_counter()
    try:
        if args.counts is not None:
            decision = assess_csv(args.counts, args.window)["decision"]
        else:
            data = _sample(args.sample) if args.sample else loads(args.window.read_text(encoding="utf-8"))
            decision = evaluate(data, schedule="retry", guard=True)["final"]["decision"]
    except (OSError, ValueError, csv.Error, RecursionError, OverflowError):
        decision = "INVALID"

    synthetic = args.sample is not None
    tree = report(decision, perf_counter() - started, synthetic=synthetic)
    try:
        with args.junit.open("xb") as stream:
            tree.write(stream, encoding="utf-8", xml_declaration=True)
    except (OSError, ValueError):
        print("Could not write the report. Use a fresh path in a writable directory.", file=sys.stderr)
        return 2

    print(_message(decision, synthetic), file=sys.stderr if decision == "INVALID" else sys.stdout)
    return EXITS.get(decision, 2)


if __name__ == "__main__":
    sys.exit(main())
