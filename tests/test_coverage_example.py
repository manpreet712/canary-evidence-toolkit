# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import unittest

from canary_evidence import evaluate, loads

ROOT = Path(__file__).resolve().parents[1] / "examples" / "coverage"


def load_sample(name):
    return loads((ROOT / (name + ".json")).read_text(encoding="utf-8"))


class CoverageTest(unittest.TestCase):
    def test_unrepresented_is_not_a_missing_outcome(self):
        with self.assertRaisesRegex(ValueError, "denominator"):
            evaluate(load_sample("unrepresented"))

    def test_unknown_outcome_can_change_the_answer(self):
        base = load_sample("unknown")
        cases = (
            ("unknown", None, "0", "1/4", "HOLD"),
            ("success", 0, "0", "0", "PROMOTE"),
            ("failure", 1, "1/4", "1/4", "STOP"),
        )
        for name, label, lo, hi, answer in cases:
            with self.subTest(name=name):
                data = load_sample(name)
                self.assertEqual(data["mix"], base["mix"])
                self.assertEqual(data["expected"], base["expected"])
                self.assertEqual(data["threshold"], base["threshold"])
                assignments = [dict(row, window=data["window"]) for row in base["assignments"]]
                self.assertEqual(data["assignments"], assignments)
                observed = {row["id"]: row["failed"] for row in base["observations"]}
                if label is not None:
                    observed["candidate-new-1"] = label
                self.assertEqual({row["id"]: row["failed"] for row in data["observations"]}, observed)
                result = evaluate(data)["final"]
                self.assertEqual((result["lower"], result["upper"], result["decision"]), (lo, hi, answer))
