# SPDX-License-Identifier: Apache-2.0
"""Show one completed AnalysisRun alongside a closed window. Never gate a rollout."""

import csv
import json
from pathlib import Path
import sys

from canary_evidence import assess_counts, loads
from canary_evidence.counts import _rows

COMPLETED = ("Successful", "Failed", "Inconclusive", "Error")
HERE = Path(__file__).resolve().parent
COUNTS = HERE.parents[1] / "canary_evidence" / "samples" / "counts"
SAMPLE = (HERE / "analysis.json", HERE / "binding.json", COUNTS / "config.json", COUNTS / "window.csv")
USAGE = "python3 -B -m examples.argo.compare (--sample | ANALYSIS.json BINDING.json CONFIG.json WINDOW.csv)"


def exact_fields(value, *names):
    if not isinstance(value, dict) or value.keys() != set(names):
        raise ValueError("expected only the documented fields")


def compare(analysis, binding, config, window):
    """Read an allowlisted projection, independent binding, count plan and CSV."""
    run, link, plan = (loads(Path(p).read_text(encoding="utf-8-sig"))
                       for p in (analysis, binding, config))
    exact_fields(run, "apiVersion", "kind", "metadata", "status")
    exact_fields(run["metadata"], "uid")
    exact_fields(run["status"], "phase")
    exact_fields(link, "analysisRunUID", "window")
    if run["apiVersion"] != "argoproj.io/v1alpha1" or run["kind"] != "AnalysisRun":
        raise ValueError("expected an AnalysisRun")
    phase = run["status"]["phase"]
    if phase not in COMPLETED:
        raise ValueError("expected a completed analysis")
    uid = run["metadata"]["uid"]
    if not isinstance(uid, str) or not 1 <= len(uid) <= 128 or not uid.isprintable() or uid.strip() != uid:
        raise ValueError("expected a nonempty opaque UID")
    if not isinstance(plan, dict) or uid != link["analysisRunUID"] or plan.get("window") != link["window"]:
        raise ValueError("run and window do not match the binding")

    # Use the checkout's strict reader and the same in-memory plan we just paired.
    with Path(window).open(encoding="utf-8-sig", newline="") as stream:
        result = assess_counts(plan, _rows(stream))
    return {
        "report_only": True,
        "argo_phase": phase,
        "evidence_decision": result["decision"],
        **{name: result[name] for name in ("lower", "upper", "threshold", "unresolved")},
    }


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args in (["--help"], ["-h"]):
        print(USAGE)
        return 0
    if args == ["--sample"]:
        args = SAMPLE
    elif len(args) != 4 or any(arg.startswith("-") for arg in args):
        print(USAGE, file=sys.stderr)
        return 2
    try:
        result = compare(*args)
    except (OSError, ValueError, csv.Error, RuntimeError, OverflowError):
        print("No comparison. Check the completed run, binding, plan and counts.", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
