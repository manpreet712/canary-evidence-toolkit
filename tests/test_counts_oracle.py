# SPDX-License-Identifier: Apache-2.0
"""Check aggregate windows against recorded requests and every possible completion."""

import unittest
from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path

from canary_evidence import evaluate, loads
from canary_evidence.counts import assess_counts

SAMPLES = Path(__file__).resolve().parents[1] / "canary_evidence" / "samples"
FIELDS = ("lower", "upper", "decision", "unresolved", "cells")


class CountsOracleTests(unittest.TestCase):
    def test_bundled_windows_match_before_any_lookup(self):
        for name in ("budget", "missing", "promote", "retry"):
            with self.subTest(sample=name):
                data = loads((SAMPLES / f"{name}.json").read_text(encoding="utf-8"))
                config = {k: data[k] for k in ("window", "mix", "threshold", "expected")}
                known = {obs["id"]: obs["failed"] for obs in data["observations"]}
                rows = {}
                for req in data["assignments"]:
                    arm, route = req["arm"], req["route"]
                    row = rows.setdefault((arm, route), dict(
                        window=req["window"], arm=arm, route=route,
                        assigned=0, observed=0, failed=0,
                    ))
                    row["assigned"] += 1
                    if req["id"] in known:
                        row["observed"] += 1
                        row["failed"] += known[req["id"]]
                expected = evaluate(data)["initial"]
                result = assess_counts(config, iter(rows.values()))
                self.assertEqual({k: result[k] for k in FIELDS}, expected)

    def test_every_small_two_route_window(self):
        # Nine legal (assigned, observed, failed) triples for each of four cells.
        triples = [(n, seen, failed) for n in (1, 2) for seen in range(n + 1)
                   for failed in range(seen + 1)]
        mix = {"read": "3/4", "write": "1/4"}
        cells = list(product(("control", "candidate"), mix))
        decisions = Counter()
        for state in product(triples, repeat=4):
            config = dict(window="sample", mix=mix, threshold="1/200",
                          expected={"control": {}, "candidate": {}})
            rows, contributions, expected_cells = [], [], []
            for (arm, route), (n, seen, failed) in zip(cells, state):
                config["expected"][arm][route] = n
                rows.append(dict(window="sample", arm=arm, route=route,
                                 assigned=n, observed=seen, failed=failed))
                expected_cells.append(dict(arm=arm, route=route, assigned=n,
                                           failures=failed, missing=n - seen))
                # Every attainable score is an integer number of eighths.
                # Enumerate completed failure totals independently in each cell.
                unit = (6 if route == "read" else 2) // n
                if arm == "control":
                    unit = -unit
                contributions.append([unit * (failed + extra) for extra in range(n - seen + 1)])
            scores = [sum(terms) for terms in product(*contributions)]
            meets_limit = {score * 200 <= 8 for score in scores}
            decision = "HOLD"
            if meets_limit == {True}:
                decision = "PROMOTE"
            elif meets_limit == {False}:
                decision = "STOP"
            expected_cells.sort(key=lambda cell: (cell["arm"], cell["route"]))
            expected = (str(Fraction(min(scores), 8)), str(Fraction(max(scores), 8)),
                        decision, sum(n - seen for n, seen, _ in state), expected_cells)
            result = assess_counts(config, rows)
            self.assertEqual(tuple(result[k] for k in FIELDS), expected, state)
            decisions[result["decision"]] += 1
        self.assertEqual(decisions, {"PROMOTE": 1836, "STOP": 1260, "HOLD": 3465})

    def test_exact_limit_at_each_endpoint(self):
        # One unresolved candidate outcome gives [1/3, 2/3].
        config = dict(window="ties", mix={"all": 1},
                      expected={"control": {"all": 2}, "candidate": {"all": 3}})
        rows = [dict(window="ties", arm=arm, route="all", assigned=n, observed=2, failed=f)
                for arm, n, f in (("candidate", 3, 1), ("control", 2, 0))]
        for limit, decision in (("1/3", "HOLD"), ("2/3", "PROMOTE"),
                                ("0." + "3" * 32, "STOP"), ("0." + "6" * 32, "HOLD")):
            with self.subTest(limit=limit):
                result = assess_counts(dict(config, threshold=limit), rows)
                self.assertEqual((result["lower"], result["upper"], result["decision"]),
                                 ("1/3", "2/3", decision))


if __name__ == "__main__":
    unittest.main()
