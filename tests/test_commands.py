# SPDX-License-Identifier: Apache-2.0
import json
import random
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from canary_evidence import compare, evaluate, loads, verdict, cannot_resolve

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "canary_evidence" / "samples"


def sample(name="retry"):
    return loads((FIXTURES / (name + ".json")).read_text(encoding="utf-8"))


def cli(*args, data=None):
    return subprocess.run([sys.executable, "-B", "-m", "canary_evidence", *args],
                          cwd=ROOT, capture_output=True, text=True, input=data)


class Commands(unittest.TestCase):
    def test_exit_status_distinguishes_every_outcome(self):
        for name, code in (("promote", 0), ("retry", 4), ("missing", 3), ("budget", 3)):
            result = cli("assess", "-", data=json.dumps(sample(name)))
            self.assertEqual(result.returncode, code, result.stderr)
            self.assertNotIn('"id":', result.stdout)
            self.assertNotIn("can-b1", result.stdout)
            self.assertEqual(json.loads(result.stdout), evaluate(sample(name)))

    def test_status_on_failure_is_not_a_hold(self):
        for text in ('{"window":1,"window":2}', '{}', 'null', '[]', '{"x":NaN}', '{"x":1.0}'):
            result = cli("assess", "-", data=text)
            self.assertEqual((result.returncode, result.stdout), (2, ""))
            self.assertNotIn("Traceback", result.stderr)

    def test_packaged_demo_and_summary_do_not_leak_identifiers(self):
        data = sample()
        result = cli("compare", "-", "--json", data=json.dumps(data))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout), compare(data))
        for text in ("demo-1", "can-b1", "checkout"):
            self.assertNotIn(text, result.stdout)
        demo = cli("demo", "--json")
        self.assertEqual(demo.returncode, 0)
        self.assertEqual(set(json.loads(demo.stdout)), {"promote", "retry", "missing", "budget"})

    def test_csv_roundtrip_and_bad_headers(self):
        src = ROOT / "examples" / "csv"
        args = ["from-csv", src/"config.json", src/"assignments.csv", src/"observations.csv",
                "--lookups", src/"lookups.csv"]
        reply = cli(*args)
        self.assertEqual(reply.returncode, 0, reply.stderr)
        self.assertEqual(json.loads(reply.stdout), sample())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "invalid.csv"
            args[3] = path
            for text in ("window,id,id\n", "window,id,failed\ndemo-1,can-b1,\n",
                         "window,id,failed\ntruncated\n"):
                path.write_text(text, encoding="utf-8")
                self.assertEqual(cli(*args).returncode, 2)

    def test_cli_override(self):
        reply = cli("assess", "-", "--no-guard", data=json.dumps(sample("budget")))
        self.assertEqual(reply.returncode, 3)
        self.assertEqual(json.loads(reply.stdout)["counts"]["calls"], 4)


class Decisions(unittest.TestCase):
    def test_scope_of_guard(self):
        for r in compare(sample("budget")):
            self.assertEqual((r["base_calls"], r["guarded_calls"]), (4, 0))
            self.assertTrue(r["wider_hold"])
            self.assertEqual(r["reason"], "insufficient_budget")

    def test_absent_budget(self):
        data = sample()
        del data["max_per_epoch"]
        del data["lookups"]
        result = evaluate(data)
        self.assertEqual(result["initial"], result["final"])
        self.assertEqual(result["reason"], "observations_only")

    def test_zero_weight_never_queried(self):
        data = sample()
        data["mix"] = {"browse":1, "checkout":0}
        result = evaluate(data, trace=True)
        self.assertEqual([v["id"] for v in result["attempts"]], ["can-b1", "can-b1"])
        self.assertEqual(result["final"]["decision"], "STOP")

    def test_typed_inputs(self):
        for item in ("1e400", "-3/0", " 1/3", "1_0", 1.1, 2, True, []):
            data = sample()
            data["threshold"] = item
            with self.assertRaises(ValueError):
                evaluate(data)
        for kwargs in (dict(schedule="typo"), dict(guard=1), dict(trace="yes")):
            with self.assertRaises(ValueError):
                evaluate(sample(), **kwargs)
        with self.assertRaises(ValueError):
            verdict(3, 2, 1)
        with self.assertRaises(ValueError):
            verdict(0., 1, 0)
        with self.assertRaises(ValueError):
            cannot_resolve(-1, 1, 0, [1], 1)

    def test_generated_partial_windows(self):
        rng = random.Random(1302)
        for _ in range(128):
            data = sample()
            data["max_per_epoch"] = rng.randrange(1, 5)
            data["observations"] = []
            data["lookups"] = []
            truth = Fraction(0)
            for row in data["assignments"]:
                bit = rng.randrange(2)
                n = data["expected"][row["arm"]][row["route"]]
                weight = Fraction(data["mix"][row["route"]]) / n
                truth += (1 if row["arm"] == "candidate" else -1) * bit * weight
                obs = dict(window=row["window"], id=row["id"], failed=bit)
                if rng.randrange(3) == 0:
                    data["observations"].append(obs)
                else:
                    for epoch in (0, 1):
                        if rng.randrange(2):
                            data["lookups"].append(dict(obs, epoch=epoch))
            for pair in compare(data):
                base = evaluate(data, schedule=pair["schedule"], trace=True, guard=False)
                guarded = evaluate(data, schedule=pair["schedule"], trace=True)
                steps = guarded["attempts"]
                self.assertEqual(steps, base["attempts"][:len(steps)])
                self.assertLessEqual(len(steps), 2 * data["max_per_epoch"])
                for step in [guarded["initial"], *steps]:
                    self.assertLessEqual(Fraction(step["lower"]), truth)
                    self.assertGreaterEqual(Fraction(step["upper"]), truth)
                if pair["decision"] != "HOLD":
                    self.assertEqual(steps, base["attempts"])
                    self.assertEqual(pair["decision"], verdict(truth, truth, Fraction(1,200)))


if __name__ == "__main__":
    unittest.main()
