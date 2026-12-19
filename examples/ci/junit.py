# SPDX-License-Identifier: Apache-2.0
"""Write a JUnit test for one offline canary comparison. No deployment actions."""

import argparse
from pathlib import Path
import sys
from time import perf_counter
import xml.etree.ElementTree as ET

from canary_evidence import evaluate, loads
from canary_evidence.cli import EXITS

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
        self.exit(2, "Expected a window JSON file and --junit followed by a new XML file.\n")


def report(decision, duration):
    tag, message = RESULTS[decision]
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
    parser = Parser(prog="python3 -m examples.ci.junit", description=__doc__, allow_abbrev=False)
    parser.add_argument("window", type=Path, help="one sealed JSON window")
    parser.add_argument("--junit", type=Path, required=True, help="new .xml file in an existing directory")
    args = parser.parse_args(argv)
    if args.junit.suffix != ".xml" or args.window == args.junit:
        parser.error("invalid report path")

    started = perf_counter()
    try:
        data = loads(args.window.read_text(encoding="utf-8"))
        decision = evaluate(data, schedule="retry", guard=True)["final"]["decision"]
    except (OSError, ValueError, RecursionError, OverflowError):
        decision = "INVALID"

    tree = report(decision, perf_counter() - started)
    try:
        with args.junit.open("xb") as stream:
            tree.write(stream, encoding="utf-8", xml_declaration=True)
    except (OSError, ValueError):
        print("Could not write the report. Use a fresh path in a writable directory.", file=sys.stderr)
        return 2

    print(RESULTS[decision][1], file=sys.stderr if decision == "INVALID" else sys.stdout)
    return EXITS.get(decision, 2)


if __name__ == "__main__":
    sys.exit(main())
