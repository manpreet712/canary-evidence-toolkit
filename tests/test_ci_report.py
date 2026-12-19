# SPDX-License-Identifier: Apache-2.0
"""Check the example exactly as a reviewer runs it."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SummaryTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.summary = Path(folder.name) / "summary.md"
        self.local = Path(folder.name) / "private-name.json"
        sample = ROOT / "canary_evidence" / "samples" / "retry.json"
        self.window = json.loads(sample.read_text(encoding="utf-8"))

    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, "-B", "-m", "examples.ci.report", *args],
            cwd=ROOT, text=True, capture_output=True, timeout=10,
            env={**os.environ, "GITHUB_STEP_SUMMARY": str(self.summary)},
        )

    def test_checked_in_report_matches_cli(self):
        proc = self.invoke()
        self.assertEqual((proc.returncode, proc.stderr), (0, ""))
        example = ROOT / "examples" / "ci" / "summary.md"
        self.assertEqual(proc.stdout, example.read_text(encoding="utf-8"))
        self.assertFalse(self.summary.exists())

    def test_append_synthetic_summary(self):
        self.summary.write_text("Earlier note\n", encoding="utf-8")
        proc = self.invoke("--job-summary")
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, "", ""))
        text = self.summary.read_text(encoding="utf-8")
        self.assertEqual(text, "Earlier note\n" + self.invoke().stdout)
        self.assertIn("| retry | Guard | 3 | 7/8 | 1 | 1 | [1/8, 1/4] | 1/200 | **STOP**", text)
        self.assertIn("| promote | Guard | 3 | 7/8 | 0 | 1 | [-1/8, 0] | 1/200 | **PROMOTE**", text)
        self.assertIn("| missing | Guard | 4 | 6/8 | 0 | 2 | [-1/8, 1/4] | 1/200 | **HOLD**", text)
        self.assertIn("| budget | Baseline | 4 | 6/12 | 0 | 6 | [-1/6, 5/6] | 1/200 | **HOLD**", text)
        self.assertIn("| budget | Guard | 0 | 2/12 | 0 | 10 | [-5/6, 5/6] | 1/200 | **HOLD**", text)

    def test_private_window_stays_local(self):
        raw = json.dumps(self.window)
        for value in (self.window["window"], *self.window["mix"], self.window["assignments"][0]["id"]):
            raw = raw.replace(json.dumps(value), json.dumps("PRIVATE|" + value))
        self.local.write_text(raw, encoding="utf-8")
        proc = self.invoke(self.local)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("| Local | Guard | 3 | 7/8 | 1 | 1 | [1/8, 1/4] | 1/200 | **STOP**", proc.stdout)
        self.assertNotIn("PRIVATE", proc.stdout + proc.stderr)
        self.assertNotIn(self.local.name, proc.stdout + proc.stderr)
        self.assertEqual(self.invoke("--job-summary", self.local).returncode, 2)
        self.assertFalse(self.summary.exists())

    def test_observation_only_does_not_simulate_lookups(self):
        self.window.pop("lookups")
        self.window["max_per_epoch"] = 0
        self.local.write_text(json.dumps(self.window), encoding="utf-8")
        proc = self.invoke(self.local)
        self.assertEqual((proc.returncode, proc.stderr), (0, ""))
        for mode in ("Baseline", "Guard"):
            self.assertIn(f"| Local | {mode} | 0 | 6/8 | 0 | 2 | [-1/8, 1/4] | 1/200 | **HOLD**", proc.stdout)
        self.assertFalse(self.summary.exists())

    def test_missing_assignment_yields_no_verdict(self):
        self.window["assignments"].pop()
        self.local.write_text(json.dumps(self.window), encoding="utf-8")
        proc = self.invoke(self.local)
        self.assertEqual((proc.returncode, proc.stdout), (2, ""))
        self.assertIn("No verdict", proc.stderr)
        self.assertNotIn(self.local.name, proc.stderr)
        self.assertFalse(self.summary.exists())

    def test_unwritable_output_is_an_error(self):
        self.summary.mkdir()
        proc = self.invoke("--job-summary")
        self.assertEqual((proc.returncode, proc.stdout), (1, ""))
        self.assertIn("Could not write", proc.stderr)
