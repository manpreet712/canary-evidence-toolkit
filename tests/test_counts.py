# SPDX-License-Identifier: Apache-2.0
"""Boundary, input and command checks for exact counts."""

from contextlib import redirect_stderr, redirect_stdout
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET

from canary_evidence import assess_counts, assess_csv, cli, junit

SAMPLE = Path(__file__).resolve().parents[1] / "canary_evidence" / "samples" / "counts"
CONFIG, WINDOW = SAMPLE / "config.json", SAMPLE / "window.csv"


def run(main, *args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = main([str(arg) for arg in args])
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class CountsTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(CONFIG.read_text(encoding="utf-8"))
        self.csv = WINDOW.read_text(encoding="utf-8")
        self.rows = list(csv.DictReader(io.StringIO(self.csv)))
        for row in self.rows:
            for key in ("assigned", "observed", "failed"):
                row[key] = int(row[key])

    def test_report_is_invariant_to_order(self):
        expected = assess_csv(CONFIG, WINDOW)
        self.assertEqual(expected, assess_counts(self.plan, reversed(self.rows)))
        self.assertEqual(expected["threshold"], "1/200")
        self.assertEqual(expected["unresolved"], 2)
        code, out, err = run(cli.main, "counts", "--sample", "--json")
        self.assertEqual((code, json.loads(out), err), (3, expected, ""))
        self.assertNotIn("rollout-7", out)

    def test_no_requests_expanded_and_zero_observed_is_valid(self):
        n = 10**30
        self.plan["expected"]["candidate"]["checkout"] = n
        self.rows[-1].update(assigned=n, observed=0)
        result = assess_counts(self.plan, self.rows)
        self.assertEqual((result["decision"], result["upper"], result["unresolved"]),
                         ("HOLD", "1/4", n))
        self.rows[-1]["observed"] = n - 1
        self.assertEqual(assess_counts(self.plan, self.rows)["upper"], f"1/{4*n}")

    def test_required_rows_including_zero_weight(self):
        self.plan["mix"] = dict(browse=1, checkout=0)
        for rows in (self.rows[:-1], self.rows * 2, [], None, [None], self.rows[:-1] + self.rows[:1]):
            with self.assertRaises(ValueError):
                assess_counts(self.plan, rows)
        self.assertEqual(assess_counts(self.plan, self.rows)["decision"], "PROMOTE")

    def test_configuration_and_row_contract(self):
        for update in (dict(lookups=[]), dict(max_per_epoch=0), dict(threshold=0.2),
                       dict(threshold="1/0"), dict(mix=dict(browse=0, checkout=0)),
                       dict(expected={}), dict(threshold=2)):
            with self.assertRaises(ValueError):
                assess_counts(dict(self.plan, **update), self.rows)
        for update in (dict(window="other"), dict(arm="unknown"), dict(route="other"),
                       dict(assigned=51), dict(observed=51), dict(failed=49), dict(failed=-1),
                       dict(id="unwanted"), dict(observed=True), dict(observed="48"),
                       dict(observed=48.0), dict(failed=None), dict(assigned=10**32)):
            with self.assertRaises(ValueError):
                assess_counts(self.plan, [*self.rows[:-1], dict(self.rows[-1], **update)])

    def test_no_silent_sample_fallback(self):
        for args in ((), (CONFIG,), ("--sample", CONFIG, WINDOW), ("--sample", CONFIG)):
            self.assertEqual(run(cli.main, "counts", *args)[:2], (2, ""))

    def test_reject_bad_input_without_echoing_paths_or_values(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "private.csv"
            bad = [self.csv + "\n", self.csv.replace("failed", "total"), self.csv + '"private',
                   self.csv.replace(",48,0", ",48,0,private"), self.csv.replace(",48,0", ",48")]
            bad += [self.csv.replace(",48,0", f",{s},0")
                    for s in ("", "private", " 48", "048", "48.0", "4e1", "+48", "-1", "1" * 33)]
            for content in [None, *bad]:
                if content is not None:
                    path.write_text(content, encoding="utf-8")
                code, out, err = run(cli.main, "counts", CONFIG, path)
                self.assertEqual((code, out), (2, ""))
                self.assertNotIn("private", err)
            path.write_text('{"window": "w", "window":"private"}', encoding="utf-8")
            self.assertIn("duplicate JSON field", run(cli.main, "counts", path, WINDOW)[2])

    def test_cli_and_junit_agree_at_limit_and_on_bad_data(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "test.csv"
            for pair, decision, expected, tag in (("48,0", "HOLD", 3, "skipped"),
                                                  ("49,0", "PROMOTE", 0, "system-out"),
                                                  ("50,2", "STOP", 4, "failure"),
                                                  ("49,50", None, 2, "error")):
                path.write_text(self.csv.replace(",48,0", "," + pair), encoding="utf-8-sig")
                code, out, _ = run(cli.main, "counts", CONFIG, path, "--json")
                self.assertEqual(code, expected)
                self.assertEqual(json.loads(out)["decision"] if out else None, decision)
                xml = Path(root) / f"result-{expected}.xml"
                self.assertEqual(run(junit.main, "--counts", CONFIG, path, "--junit", xml)[0], expected)
                self.assertIsNotNone(ET.parse(xml).find(".//testcase/" + tag))
                self.assertNotIn("checkout", xml.read_text(encoding="utf-8"))
