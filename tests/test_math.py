# SPDX-License-Identifier: Apache-2.0
"""Check finite-window decisions by enumerating possible observation histories."""

import unittest
from fractions import Fraction
from itertools import product

from canary_evidence.core import cannot_resolve, verdict


def reachable_intervals(signed_weights):
    """Yield the successful reads used and the range of compatible complete scores."""
    n = len(signed_weights)
    complete = {}
    for labels in product((0, 1), repeat=n):
        complete[labels] = sum(w * y for w, y in zip(signed_weights, labels))

    # A position represents one distinct ID, even when several weights match.
    # A miss spends a call but rules out no completions. For an at-most budget
    # one can omit all misses when looking for any possible decisive history.
    for partial in product((None, 0, 1), repeat=n):
        observed = [(i, y) for i, y in enumerate(partial) if y is not None]
        scores = [
            score for labels, score in complete.items()
            if all(labels[i] == y for i, y in observed)
        ]
        yield len(observed), min(scores), max(scores)


class TestDecisionMath(unittest.TestCase):
    def test_threshold_ties_are_asymmetric(self):
        self.assertEqual(verdict(3, 3, 3), "PROMOTE")
        self.assertEqual(verdict(-1, 3, 3), "PROMOTE")
        self.assertEqual(verdict(3, 8, 3), "HOLD")
        self.assertEqual(verdict(4, 8, 3), "STOP")
        weights = (3, 2, 2, 1)
        # One read can lift the lower end to 3 or lower the upper end to 5.
        self.assertTrue(cannot_resolve(0, 8, 3, weights, 1))
        self.assertFalse(cannot_resolve(0, 8, 5, weights, 1))
        self.assertFalse(cannot_resolve(0, 8, 2, weights, 1))

    def test_equal_weights_are_distinct_opportunities(self):
        weights = (2, 3, 2, 3, 2)
        self.assertTrue(cannot_resolve(-6, 6, 0, iter(weights), 1))
        self.assertFalse(cannot_resolve(-6, 6, 0, iter(weights), 2))

    def test_rational_endpoints_below_float_resolution(self):
        delta = Fraction(1, 2**90)
        q = Fraction(1, 4)
        weights = (q / 2, delta, q, q / 2)
        hi = sum(weights)
        self.assertEqual(verdict(q, q + delta, q), "HOLD")
        self.assertEqual(verdict(q + delta, hi, q), "STOP")
        self.assertTrue(cannot_resolve(Fraction(0), hi, q, weights, 1))
        self.assertFalse(cannot_resolve(Fraction(0), hi, q + delta, weights, 1))

    def test_guard_against_exhaustive_binary_completions(self):
        for n in range(1, 5):
            for weights in product(range(4), repeat=n):
                # Alternate control and candidate signs. The guard itself
                # receives only absolute weights and the starting interval.
                signed = [w if i % 2 else -w for i, w in enumerate(weights)]
                histories = list(reachable_intervals(signed))
                _, low, high = histories[0]  # All labels are initially unknown.
                for threshold in range(low, high):  # Precisely the HOLD cases.
                    needed = min(
                        count for count, lo, hi in histories
                        if hi <= threshold or lo > threshold
                    )
                    for remaining in range(n + 2):
                        self.assertEqual(
                            cannot_resolve(low, high, threshold, weights, remaining),
                            remaining < needed,
                            (signed, low, high, threshold, remaining, needed),
                        )


if __name__ == "__main__":
    unittest.main()
