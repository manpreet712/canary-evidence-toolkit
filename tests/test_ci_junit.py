# SPDX-License-Identifier: Apache-2.0
"""Exercise the JUnit adapter through its public command."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "canary_evidence" / "samples"


class JUnitTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.local = Path(folder.name) / "PRIVATE-input.json"
        self.output = Path(folder.name) / "PRIVATE-report.xml"

    def invoke(self, *args):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "examples.ci.junit", *args],
            cwd=ROOT, text=True, capture_output=True, timeout=10,
        )
        self.assertNotIn("PRIVATE", result.stdout + result.stderr)
        return result

    def check_result(self, window, status, tag, message):
        proc = self.invoke(window, "--junit", self.output)
        self.assertEqual(proc.returncode, status, proc.stderr)
        self.assertIn(message, proc.stderr if status == 2 else proc.stdout)
        xml = self.output.read_text(encoding="utf-8")
        self.assertNotIn("PRIVATE", xml)
        root = ET.fromstring(xml)
        self.assertEqual(root.tag, "testsuites")
        self.assertEqual(len(root), 1)
        suite = root.find("testsuite")
        self.assertEqual(len(suite), 1)
        case = suite.find("testcase")
        for node in (root, suite):
            self.assertEqual(node.get("tests"), "1")
            for field, child in (("failures", "failure"), ("errors", "error"), ("skipped", "skipped")):
                self.assertEqual(int(node.get(field)), int(tag == child))
            self.assertEqual(node.get("time"), case.get("time"))
        self.assertGreaterEqual(float(case.get("time")), 0)
        self.assertEqual(case.get("classname"), "CanaryEvidence")
        self.assertTrue(case.get("name"))
        self.assertEqual(case.get("file"), "examples/ci/junit.py")
        self.assertEqual([element.tag for element in case], [tag])
        self.assertIn(message, case[0].text)
        if status:
            self.assertEqual(case[0].get("message"), case[0].text)
        self.output.unlink()
        return case.get("name")

    def test_same_test_identity_for_all_replays(self):
        names = set()
        for sample, status, tag, label in (
            ("promote", 0, "system-out", "PROMOTE"),
            ("retry", 4, "failure", "STOP"),
            ("budget", 3, "skipped", "HOLD"),
            ("missing", 3, "skipped", "HOLD"),
        ):
            with self.subTest(sample=sample):
                names.add(self.check_result(SAMPLES / f"{sample}.json", status, tag, label))
        self.assertEqual(len(names), 1)

    def test_private_window_and_missing_assignment(self):
        raw = (SAMPLES / "retry.json").read_text(encoding="utf-8")
        for value in ("demo-1", "can-b1", "browse"):
            raw = raw.replace(value, "PRIVATE<&" + value)
        self.local.write_text(raw, encoding="utf-8")
        self.check_result(self.local, 4, "failure", "STOP")
        data = json.loads(raw)
        data["assignments"].pop()
        self.local.write_text(json.dumps(data), encoding="utf-8")
        self.check_result(self.local, 2, "error", "No verdict")

    def test_absent_unreadable_and_malformed_windows(self):
        self.check_result(self.local, 2, "error", "No verdict")
        for raw in (b"\xff", b'{"PRIVATE":', b'{"x": 1, "x": 2}'):
            self.local.write_bytes(raw)
            self.check_result(self.local, 2, "error", "No verdict")

    def test_refuse_existing_report_and_invalid_arguments(self):
        source = SAMPLES / "promote.json"
        self.output.write_text("preserve", encoding="utf-8")
        for args in ((source, "--junit", self.output), (source, "--junit", self.local),
                     (source, "--junit", self.local / "out.xml"), ("--PRIVATE",)):
            proc = self.invoke(*args)
            self.assertEqual((proc.returncode, proc.stdout), (2, ""))
        self.assertEqual(self.output.read_text(encoding="utf-8"), "preserve")
        self.assertFalse(self.local.exists())
