# SPDX-License-Identifier: Apache-2.0
"""Test the Argo comparison as a report separate from deployment authorization."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from examples.argo.compare import SAMPLE, main


class AnalysisComparisonTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.paths = [Path(directory.name) / p.name for p in SAMPLE]
        for source, target in zip(SAMPLE, self.paths):
            target.write_bytes(source.read_bytes())
        self.runfile, self.link, self.plan, self.counts = self.paths
        self.run_data = json.loads(self.runfile.read_text(encoding="utf-8"))

    def invoke(self, *args):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(map(str, args)))
        text = out.getvalue() + err.getvalue()
        for private in ("run-a", "rollout-7", "checkout", "PRIVATE", str(self.runfile)):
            self.assertNotIn(private, text)
        return code, out.getvalue(), err.getvalue()

    def reject(self, *paths):
        code, out, err = self.invoke(*(paths or self.paths))
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err)

    def write(self, path, data):
        path.write_text(json.dumps(data), encoding="utf-8")

    def test_sample_matches_explicit_files(self):
        sample = self.invoke("--sample")
        self.assertEqual(self.invoke(*self.paths), sample)
        code, out, err = sample
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out), dict(
            argo_phase="Successful", evidence_decision="HOLD", lower="0",
            upper="1/100", threshold="1/200", unresolved=2, report_only=True,
        ))

    def test_terminal_phase_and_counts_remain_independent(self):
        original = self.counts.read_text(encoding="utf-8")
        for phase in ("Successful", "Failed", "Error", "Inconclusive"):
            self.write(self.runfile, dict(self.run_data, status={"phase": phase}))
            for pair, expected in (("48,0", "HOLD"), ("49,0", "PROMOTE"), ("50,2", "STOP")):
                with self.subTest(phase=phase, pair=pair):
                    self.counts.write_text(original.replace("48,0", pair), encoding="utf-8")
                    code, out, err = self.invoke(*self.paths)
                    self.assertEqual((code, err), (0, ""))
                    result = json.loads(out)
                    self.assertEqual((result["argo_phase"], result["evidence_decision"]), (phase, expected))

    def test_reject_nonterminal_unknown_and_nested_phase(self):
        for phase in ("Pending", "Running", "Succeeded", "HOLD", "", None, []):
            self.write(self.runfile, dict(self.run_data, status={"phase": phase}))
            self.reject()
        self.write(self.runfile, dict(self.run_data, status={"metricResults": [{"phase": "Successful"}]}))
        self.reject()

    def test_reject_extra_fields_wrong_resource_or_duplicate_keys(self):
        for change in (dict(kind="Rollout"), dict(apiVersion="other"),
                       dict(spec={"args": ["PRIVATE"]}), dict(metadata={"uid": "run-a", "name": "PRIVATE"}),
                       dict(status={"phase": "Successful", "message": "PRIVATE"})):
            self.write(self.runfile, dict(self.run_data, **change))
            self.reject()
        self.runfile.write_text('{"kind":"PRIVATE","kind":"AnalysisRun"}', encoding="utf-8")
        self.reject()

    def test_reject_missing_wrong_or_ambiguous_link(self):
        for uid, window in (("other", "rollout-7"), ("run-a", "other"), ("", "rollout-7"), (None, "rollout-7")):
            self.write(self.link, {"analysisRunUID": uid, "window": window})
            self.reject()
        self.write(self.link, {"analysisRunUID": "run-a", "window": "rollout-7", "extra": 0})
        self.reject()
        self.link.unlink()
        self.reject()

    def test_invalid_or_incomplete_counts_never_produce_a_phase_alone(self):
        original = self.counts.read_text(encoding="utf-8")
        for content in (original.replace("rollout-7", "other"), original.replace("48,0", "51,0"),
                        original.replace("48,0", "48.0,0"), "\n".join(original.splitlines()[:-1])):
            self.counts.write_text(content, encoding="utf-8")
            self.reject()

    def test_no_implicit_sample_or_mixed_sources(self):
        self.assertEqual(self.invoke()[0], 2)
        self.reject("--sample", *self.paths)
        self.reject(*self.paths[:3])
