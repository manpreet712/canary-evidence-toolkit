# SPDX-License-Identifier: Apache-2.0
"""Run the packaged commands away from the checkout, including zip imports."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]


class PackagedCITest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)
        self.output = self.work / "result.xml"

    def run_adapter(self, command, *args):
        app = self.work / f"{command}.pyz"
        package = ROOT / "canary_evidence"
        with zipfile.ZipFile(app, "w") as archive:
            for file in (*package.glob("*.py"), *package.glob("samples/**/*.json"),
                         *package.glob("samples/counts/*.csv")):
                archive.write(file, file.relative_to(ROOT))
            archive.writestr("__main__.py", f"from canary_evidence.{command} import main\n"
                                            "raise SystemExit(main())\n")
        return subprocess.run(
            [sys.executable, "-I", app, *args], cwd=self.work,
            capture_output=True, text=True, timeout=10,
        )

    def test_packaged_summary(self):
        result = self.run_adapter("report")
        self.assertEqual(result.returncode, 0, result.stderr)
        sample = ROOT / "examples" / "ci" / "summary.md"
        self.assertEqual(result.stdout, sample.read_text(encoding="utf-8"))

    def test_packaged_junit_sample_preserves_hold(self):
        result = self.run_adapter("junit", "--sample", "budget", "--junit", self.output)
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertIn("Synthetic sample. HOLD", result.stdout)
        self.assertIn("Synthetic sample. HOLD", ET.parse(self.output).findtext(".//skipped"))

    def test_counts_from_a_local_csv_under_zip_import(self):
        counts = ROOT / "canary_evidence" / "samples" / "counts"
        result = self.run_adapter("junit", "--counts", counts / "config.json", counts / "window.csv",
                                  "--junit", self.output)
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertIn("HOLD", ET.parse(self.output).findtext(".//skipped"))

    def test_ambiguous_or_missing_inputs_fail_without_a_report(self):
        for args in ((), ("--counts", "PRIVATE.json"), ("--sample", "budget", "PRIVATE.json"),
                     ("--sample", "budget", "--counts", "PRIVATE.json", "PRIVATE.csv")):
            with self.subTest(args=args):
                result = self.run_adapter("junit", *args, "--junit", self.output)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("PRIVATE", result.stdout + result.stderr)
                self.assertFalse(self.output.exists())
