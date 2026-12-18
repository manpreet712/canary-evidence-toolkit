# SPDX-License-Identifier: Apache-2.0
"""Run with python3 -B -m unittest -v from this directory."""

import json
import subprocess
import sys
import unittest
from copy import deepcopy
from fractions import Fraction
from itertools import product
from pathlib import Path

from canary_evidence import core, schema, evaluate, loads

HERE = Path(__file__).resolve().parents[1]


def fixture():
    return json.loads((HERE / "canary_evidence/samples/retry.json").read_text(encoding="utf-8"))


class BoundsTests(unittest.TestCase):
    def test_all_partial_windows_against_every_completion(self):
        data = fixture()
        data["mix"] = {"browse": "2/7", "checkout": "5/7"}
        data["threshold"] = "1/7"
        mix, threshold, assignments, _, _ = schema.validate(data)
        # Independent signed contributions in units of 1/42, in fixture row order.
        units = (-6, -6, -15, -15, 4, 4, 4, 30)
        for states in product((None, 0, 1), repeat=8):
            known = {k: s for k, s in zip(assignments, states) if s is not None}
            result = core.interval(mix, threshold, assignments, known)
            choices = [(0, 1) if s is None else (s,) for s in states]
            scores = [sum(u * y for u, y in zip(units, labels))
                      for labels in product(*choices)]
            self.assertEqual(Fraction(result["lower"]), Fraction(min(scores), 42))
            self.assertEqual(Fraction(result["upper"]), Fraction(max(scores), 42))
            expected = "PROMOTE" if max(scores) <= 6 else "STOP" if min(scores) > 6 else "HOLD"
            self.assertEqual(result["decision"], expected)

    def test_exact_threshold_and_no_lookups_for_definite_results(self):
        for threshold, status in (("1/4", "PROMOTE"), ("-1/8", "HOLD"), ("-1/7", "STOP")):
            data = fixture()
            data["threshold"] = threshold
            result = evaluate(data)
            self.assertEqual(result["initial"]["decision"], status)
            if status != "HOLD":
                self.assertEqual(result["attempts"], [])

    def test_third_route_and_nonterminating_weight(self):
        data = fixture()
        data["mix"] = {"browse": "2/3", "checkout": "1/6", "search": "1/6"}
        for arm in schema.ARMS:
            data["expected"][arm]["search"] = 1
            data["assignments"].append(dict(window="demo-1", id=arm, arm=arm, route="search"))
        data["max_per_epoch"] = 0
        result = evaluate(data)
        self.assertEqual(result["final"]["lower"], "-1/4")
        self.assertEqual(result["final"]["upper"], "7/18")
        self.assertEqual(result["attempts"], [])


class RecoveryTests(unittest.TestCase):
    def test_example_cli(self):
        run = subprocess.run([sys.executable, "-B", "-m", "canary_evidence", "assess",
                              "canary_evidence/samples/retry.json", "--trace"],
                             cwd=HERE, text=True, capture_output=True, check=False)
        self.assertEqual(run.returncode, 4)
        result = json.loads(run.stdout)
        self.assertEqual(result["counts"], dict(limit=4, calls=3, hits=1, misses=2))
        self.assertEqual([(a["epoch"], a["id"], a["failed"]) for a in result["attempts"]],
                         [(0, "can-b1", None), (0, "ref-c1", None), (1, "can-b1", 1)])
        for state in (result["initial"], *result["attempts"][:2]):
            self.assertEqual((state["lower"], state["upper"], state["decision"]),
                             ("-1/8", "1/4", "HOLD"))
            self.assertEqual(state["unresolved"], 2)
        final = result["final"]
        self.assertEqual((final["lower"], final["upper"], final["decision"]),
                         ("1/8", "1/4", "STOP"))
        self.assertEqual(final["unresolved"], 1)

    def test_unavailable_records_remain_unknown(self):
        data = fixture()
        data["lookups"] = []
        result = evaluate(data)
        self.assertEqual(result["counts"], dict(limit=4, calls=4, hits=0, misses=4))
        self.assertEqual(result["initial"], result["final"])
        self.assertEqual(result["final"]["decision"], "HOLD")

    def test_success_is_a_hit_and_stops_early(self):
        data = fixture()
        data["lookups"] = [dict(window="demo-1", epoch=0, id="can-b1", failed=0)]
        snapshot = deepcopy(data)
        result = evaluate(data)
        self.assertEqual(data, snapshot)
        self.assertEqual(result["final"]["decision"], "PROMOTE")
        self.assertEqual(result["counts"], dict(limit=4, calls=1, hits=1, misses=0))

    def test_later_wave_prefers_misses_then_unused_ids(self):
        data = fixture()
        data["observations"] = []
        data["lookups"] = [dict(window="demo-1", epoch=0, id="can-b2", failed=1)]
        result = evaluate(data, trace=True, guard=False)
        self.assertEqual([a["id"] for a in result["attempts"]],
                         ["can-b1", "can-b2", "can-b1", "can-b3"])
        self.assertEqual(result["final"]["decision"], "HOLD")
        self.assertEqual(result["final"]["unresolved"], 7)


class ValidationTests(unittest.TestCase):
    def test_missing_or_incorrect_denominators(self):
        for operation in ("no route", "zero", "wrong count", "lost assignment"):
            with self.subTest(operation=operation), self.assertRaises(ValueError):
                data = fixture()
                counts = data["expected"]["candidate"]
                if operation == "no route":
                    del counts["checkout"]
                elif operation == "zero":
                    counts["browse"] = 0
                elif operation == "wrong count":
                    counts["checkout"] = 3
                else:
                    data["assignments"].pop(4)  # The missing row has no observed outcome.
                evaluate(data)

    def test_duplicates_and_mixed_windows(self):
        for section in ("assignments", "observations", "lookups"):
            data = fixture()
            data[section][0]["window"] = "unrelated"
            with self.assertRaisesRegex(ValueError, "wrong window"):
                evaluate(data)
            data = fixture()
            data[section].append(data[section][0])
            with self.assertRaisesRegex(ValueError, "duplicate"):
                evaluate(data)
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            loads('{"failed": 1, "failed": 0}')

    def test_invalid_labels_and_unknown_ids(self):
        for section in ("observations", "lookups"):
            for invalid in (-1, 2, "0", True, 1.0, [], {}):
                data = fixture()
                data[section][0]["failed"] = invalid
                with self.assertRaises(ValueError):
                    evaluate(data)
            data = fixture()
            data[section][0]["id"] = "other"
            with self.assertRaisesRegex(ValueError, "unassigned"):
                evaluate(data)
        data = fixture()
        data["observations"][0]["failed"] = None
        with self.assertRaises(ValueError):
            evaluate(data)

    def test_conflicting_replies_even_if_unused(self):
        data = fixture()
        data["lookups"][0]["failed"] = 0
        with self.assertRaisesRegex(ValueError, "conflicting"):
            evaluate(data)
        data = fixture()
        data["lookups"][-1]["id"] = "ref-b1"
        with self.assertRaisesRegex(ValueError, "conflicting"):
            evaluate(data)

    def test_bad_policy_values(self):
        for field, value in (("threshold", 0.005), ("threshold", "1/0"),
                             ("mix", {"browse": "-1/2", "checkout": "3/2"}),
                             ("mix", {"browse": "1/2", "checkout": "1/3"}),
                             ("max_per_epoch", 9), ("max_per_epoch", -1),
                             ("max_per_epoch", True)):
            data = fixture()
            data[field] = value
            with self.assertRaises(ValueError):
                evaluate(data)


if __name__ == "__main__":
    unittest.main()
