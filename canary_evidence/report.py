# SPDX-License-Identifier: Apache-2.0
"""Summarize synthetic canary windows or inspect one trusted local window."""

import argparse
from importlib.resources import files
import os
from pathlib import Path
import sys

from . import evaluate, loads

SAMPLES = files("canary_evidence") / "samples"
CASES = ("retry", "promote", "missing", "budget")


def row(label, mode, report):
    final = report["final"]
    total = sum(cell["assigned"] for cell in final["cells"])
    failed = sum(cell["failures"] for cell in final["cells"])
    known = total - final["unresolved"]
    return (f'| {label} | {mode} | {report["counts"]["calls"]} | {known}/{total} | '
            f'{failed} | {final["unresolved"]} | [{final["lower"]}, {final["upper"]}] | '
            f'{report["threshold"]} | **{final["decision"]}** |')


def render(path=None):
    cases = [("Local", path)] if path else [(name, SAMPLES / f"{name}.json") for name in CASES]
    title = "Local window" if path else "Synthetic windows"
    lines = [
        f"# Canary evidence · {title}",
        "",
        "**Report only.** A successful job means the report ran. Keep rollout approval separate.",
        "",
        "Excess is the candidate failure rate minus the control rate at a fixed route mix. "
        "Counts combine both arms. A limit of 1/200 means 0.5 percentage points.",
        "",
        "| Case | Policy | Reads | Known/assigned | Known failures | Missing | Excess range | Limit | Verdict |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | --- |",
    ]
    for name, source in cases:
        data = loads(source.read_text(encoding="utf-8"))
        base = evaluate(data, guard=False)
        guard = evaluate(data)
        decision = base["final"]["decision"]
        if (decision != guard["final"]["decision"] or
                (decision != "HOLD" and base["attempts"] != guard["attempts"])):
            raise RuntimeError("disagreement")
        lines.extend((row(name, "Baseline", base), row(name, "Guard", guard)))
    lines.extend([
        "",
        "PROMOTE means even the upper bound meets the limit. STOP means the lower bound exceeds it. "
        "HOLD means the unknown outcomes could change the answer.",
        "",
        "Both policies use the same retry schedule. The guard skips reads when the remaining budget "
        "cannot settle the verdict. Reads count simulated attempts, including unsuccessful lookups.",
        "",
    ])
    if not path:
        lines.append("**Review the budget case.** Four extra reads reduce missing outcomes from ten to six. "
                     "The verdict stays on HOLD. What diagnostic decision, if any, would justify those reads?")
    return "\n".join(lines).rstrip() + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("window", type=Path, nargs="?", help="local JSON for terminal review")
    parser.add_argument("--job-summary", action="store_true", help="append bundled examples only")
    args = parser.parse_args(argv)
    if args.window and args.job_summary:
        parser.error("only bundled synthetic windows may be sent to the job summary")
    try:
        report = render(args.window)
    except (OSError, ValueError, RecursionError, OverflowError):
        print("No verdict. Check window readability, assignments and labels.", file=sys.stderr)
        return 2
    except RuntimeError:
        print("No verdict. Baseline and guard disagree.", file=sys.stderr)
        return 1
    if args.job_summary:
        try:
            with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as output:
                output.write(report)
        except (KeyError, OSError, ValueError):
            print("Could not write the job summary.", file=sys.stderr)
            return 1
    else:
        print(report, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
