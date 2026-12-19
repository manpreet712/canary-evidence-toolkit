# Can missing outcomes change a canary decision?

[Open the sample report](summary.md) or generate it locally. Start with the two **budget** rows. The baseline uses four lookups, leaving six unknown outcomes. The guard spends no reads and leaves ten unknown. Both return HOLD. What diagnostic action would make those four lookups worth the cost?

## Run locally

Use Python 3.10 or later from the root of the current source tree. The example needs no packages, service account, cluster or network access. It uses the existing v0.1.0 evaluator. The standalone release wheel does not include this example.

```sh
python3 -B -m examples.ci.report
```

This compares four synthetic windows using the same retry schedule with and without the guard. Counts combine both arms. The bounds use the specified route mix and describe uncertainty from missing outcomes in a fixed window. They do not quantify sampling uncertainty or predict production performance.

To inspect a single window, try the retry case.

```sh
python3 -B -m examples.ci.report canary_evidence/samples/retry.json
```

A late candidate failure puts the excess between 1/8 and 1/4. Even the lower bound exceeds the limit of 1/200, so the missing control outcome cannot change STOP. Try `promote.json` in the same directory to see what happens when that candidate request succeeds.

## Review a completed rollout

1. Copy the [review record](../../DECISION.md) to a private directory. Write down your original decision and the conditions that would change it.
2. Establish assignment counts independently of the outcome log. If you lack those counts, record the gap and stop. Use the [fleet coverage exercise](../coverage/README.md) to distinguish a missing outcome from a missing assignment.
3. Prepare an authorized, de-identified JSON window using the [window contract](../../docs/contract.md). To assess observations alone, omit `lookups` and set `max_per_epoch` to zero. Lookups simulate scripted replies and never contact a live service.
4. Replace the sample path in the single-window command with the private file path. Run it locally. The report omits identifiers, but aggregate counts can still be sensitive. Keep the data and output outside GitHub and shared logs.
5. Record what changed or stayed the same and why. Distinguish sample practice from a review of your own rollout. Share only approved, redacted findings.

| Report exit | Meaning |
| --- | --- |
| 0 | Reporting succeeded. PROMOTE, STOP and HOLD can all return 0. |
| 1 | The job summary could not be written or the baseline and guard disagreed. |
| 2 | The input or arguments were invalid. No verdict was issued. |

These are the report command's exit codes. The [assess command](../../README.md#read-the-verdict) has separate decision codes. Keep this report independent of deployment approvals.

## Optional GitHub Actions rehearsal

The [manual workflow](../../.github/workflows/canary-evidence-report.yml) runs the tests and writes the four synthetic windows to the [job summary](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands#adding-a-job-summary). It accepts no input files, requests only read access to repository contents and does not persist checkout credentials. It has no deployment step.

GitHub requires [write access to run the workflow manually](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow). In a trusted copy with Actions enabled and the workflow on the default branch, select **Actions → Canary evidence rehearsal (report only) → Run workflow**. Choose the default branch and open the completed run's summary. Anyone can view the [same report](summary.md) without running a job.

To test the summary writer locally on macOS or Linux, use a fresh temporary file.

```sh
summary=$(mktemp) && GITHUB_STEP_SUMMARY="$summary" python3 -B -m examples.ci.report --job-summary && cat "$summary"
```

OpenAI ChatGPT and Codex assisted with this example, documentation and tests.
