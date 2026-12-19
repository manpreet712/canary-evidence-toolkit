# Canary Evidence Toolkit

Would you promote a canary if every visible request succeeded but some outcomes were missing? Compare the best and worst possible failure rates for the candidate relative to the control. Find out when further lookups can change the decision.

**[Try the five-minute lab on Killercoda](https://killercoda.com/manpreet712/scenario/canary-evidence)** · [Run the lab offline](https://github.com/manpreet712/deadline-warning-audit-toolkit/tree/killercoda/canary-evidence) · [Share trial feedback](https://github.com/manpreet712/canary-evidence-toolkit/issues/new?template=trial.yml)

In the lab, distinguish a fleet that received no candidate requests from one with a missing result. You can also [try the interactive replay](https://manpreet712.github.io/canary-evidence-toolkit/) without signing in.

Use the Python toolkit to review a completed rollout or rehearse a telemetry outage. The evaluator reads local data and makes no network calls, traffic changes or deployment decisions.

**[Compare an Argo Rollouts analysis with request outcomes](examples/argo/README.md)** from a source checkout. See why a completed analysis can say `Successful` while two unresolved requests leave the evidence at `HOLD`. The comparison is a report only.

## Check a rollout without request IDs

Use a virtual environment with Python 3.10 or newer. Install the release wheel directly from GitHub and try the bundled synthetic window.

```sh
python3 -m pip install --no-deps https://github.com/manpreet712/canary-evidence-toolkit/releases/download/v0.2.0/canary_evidence_toolkit-0.2.0-py3-none-any.whl
canary-evidence counts --sample
```

**Expect HOLD and exit 3.** All 398 visible requests succeeded. Two candidate checkout outcomes are unknown. The possible excess failure rate ranges from 0% to 1%, crossing the 0.5% limit. One more confirmed success would bring the upper bound down to the limit.

[Try the four-row CSV](examples/counts/README.md) or supply exact totals for a closed window using `canary-evidence counts config.json window.csv --json`. Use independent assignment counts. The aggregate check cannot replay per-request lookups. Use `canary-evidence-report` for the four request-level examples.

The [Canary Evidence GitHub Action](https://github.com/marketplace/actions/canary-evidence) runs this comparison inside a Linux job. Once both files are in the workspace, add this step pinned to the v1.0.0 commit.

```yaml
- name: Check canary counts
  uses: manpreet712/canary-evidence-action@98dd091979179af2de20422cf5c808e1b2f19321 # v1.0.0
  with:
    config: evidence/config.json
    counts: evidence/window.csv
```

Only PROMOTE passes the step. See the [security policy](SECURITY.md) for handling sensitive rollout data and reporting a concern privately.

## Review a canary in five minutes

**[Read the sample report](examples/ci/summary.md)** or reproduce it from this repository's root with Python 3.10 or later. No installation or credentials are required.

```sh
python3 -B -m examples.ci.report
```

Compare the two **budget** rows. Four extra reads reduce the missing outcomes from ten to six. Both rows still say HOLD. Would those reads change your next diagnostic step?

The [report guide](examples/ci/README.md) covers local use with your own data and an optional manual GitHub Actions job for synthetic samples. A successful job means the report ran. Keep deployment approval separate.

Try the [fleet coverage exercise](examples/coverage/README.md) to decide when to retrieve a missing outcome and when to collect a new window. Use a private copy of the [review record](DECISION.md) to document your decision.

**[Review a canary in GitLab CI or Jenkins](examples/ci/JUNIT.md)**. See how a test view represents HOLD and why the job exits with a nonzero status.

## Explore the interactive replay

[Open the interactive canary replay](https://manpreet712.github.io/canary-evidence-toolkit/). No installation or sign-in is needed. The page replays synthetic examples from v0.1.0 and sends no trial results.

- Choose **Late failure**, then **Show outcome**. Select **See late success** to see how changing a single request outcome changes STOP to PROMOTE.
- Choose **Four-read limit**, then **See all four reads**. The range narrows, but the decision stays on HOLD. Would those extra records help you diagnose an incident?

## Run a local trial

Use Python 3.10 or later. From the source directory containing this README, run the following commands. No installation, cluster, credentials or third-party runtime packages are needed.

```sh
python3 -m canary_evidence demo
python3 -m canary_evidence compare canary_evidence/samples/retry.json
python3 -m unittest discover -v
```

For the second command expect these results. Base and Guard count attempted reads of scripted replies. A failed lookup costs a slot.

| Schedule | Decision | Base | Guard | Wider HOLD |
| --- | --- | ---: | ---: | --- |
| now | HOLD | 2 | 2 | no |
| wait | STOP | 1 | 1 | no |
| fresh | HOLD | 2 | 2 | no |
| retry | STOP | 3 | 3 | no |

The sample has six known successes and two missing records. After two early misses, a later retry reveals a failed candidate request. Even if the unknown control outcome were also a failure, the candidate would be worse by 1/8, above the limit of 1/200. The later read is a successful lookup of an application failure.

Run the budget sample next. Four returned labels could narrow the interval, yet even the most helpful four cannot settle it. The guard keeps HOLD with zero reads. The baseline records four responses, so it leaves more detail for an operator to inspect.

```sh
python3 -m canary_evidence compare canary_evidence/samples/budget.json --json
```

## Read the verdict

Let L and U be the smallest and largest candidate-minus-control failure-rate differences possible for the sealed requests. Both arms use one fixed target route mix. A threshold of 0.005 means half a percentage point.

| Condition | Output | Exit | Meaning |
| --- | --- | ---: | --- |
| U ≤ threshold | PROMOTE | 0 | This one comparison passes for every completion. |
| L > threshold | STOP | 4 | Every completion exceeds the limit. |
| L ≤ threshold < U | HOLD | 3 | The missing outcomes could change the verdict. |
| Input rejected | No verdict | 2 | Repair the input. Never count validation failure as a pass. |

The **assess** and **counts** commands and the JUnit adapter use decision exit codes. The demo, compare and from-csv commands return 0 on successful reporting, regardless of the displayed decisions. No result authorizes a real rollout. Keep statistical checks, latency limits, emergency stops and manual approval independent.

## Bring a window of your own

Start from the CSVs in examples/csv. Use opaque request IDs. Freeze the expected counts independently of the outcome log. If your only evidence is an incomplete list of outcomes, this check has no trustworthy denominator. Never infer the missing assignment counts from that same log.

```sh
mkdir -p local
python3 -m canary_evidence from-csv examples/csv/config.json \
  examples/csv/assignments.csv examples/csv/observations.csv \
  --lookups examples/csv/lookups.csv > local/window.json
python3 -m canary_evidence compare local/window.json
```

For an observation-only assessment, omit the lookup file and set max_per_epoch to 0. The JSON result includes both endpoints as exact fractions, per-cell counts, an attempt history and the reason collection ended. Use --trace only when request identifiers may be logged. To collect more diagnostic detail within the same schedule, choose --no-guard. Use --schedule now, wait, fresh or retry. The default is retry.

```sh
python3 -m canary_evidence assess canary_evidence/samples/promote.json
```

The Python interface uses the same input contract.

```python
from pathlib import Path
from canary_evidence import compare, evaluate, loads

window = loads(Path("canary_evidence/samples/retry.json").read_text(encoding="utf-8"))
report = evaluate(window, schedule="retry")
print(report["final"]["decision"], report["counts"])
print(compare(window))
```

## What you can test

- [Inputs, schedules and output fields](docs/contract.md)
- [The interval calculation and early exit rule](docs/method.md)
- [A five-minute independent trial](docs/trial.md)
- [Contributing and reporting findings](CONTRIBUTING.md)

The four replay schedules visit unknown IDs in lexical order. They demonstrate the decision rule and timing choices. They omit learned rankings, actual HTTP calls and controller integrations. Comparing schedules on different inputs does not establish an optimal policy. A HOLD can be the correct result.

## Share a trial result

Would one more lookup change your rollout decision or help you diagnose a failure? [Open the optional feedback form](https://github.com/manpreet712/canary-evidence-toolkit/issues/new?template=trial.yml) to report a result, a disagreement or a blocker. An unchanged decision is useful too.

GitHub issues are public. Keep real records private and use synthetic examples for any reproduction. The form distinguishes a practice run from first or repeat use on your own inputs.

## License and attribution

Apache License 2.0. See [LICENSE](LICENSE). Maintainer and independent researcher — Manpreet Singh Sachdeva. OpenAI ChatGPT and Codex assisted with implementation, tests and documentation. No employer affiliation or endorsement is implied.
