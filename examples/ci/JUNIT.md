# Show a canary comparison in a CI test report

A release reviewer sees a skipped test. Did the check run? Here, a skipped result means the comparison ran and the missing outcomes could still change the answer. **HOLD returns exit 3.** Preserve that status even if a test viewer shows no failures.

## Try it with one synthetic window

Use Python 3.10 or later from the root of a source checkout. The standalone wheel omits the examples. Choose a new XML filename for each run.

```sh
mkdir -p local
python3 -B -m examples.ci.junit canary_evidence/samples/budget.json --junit local/canary.xml
```

Expect HOLD and exit 3. The candidate and control each have one confirmed success and five missing outcomes. Even four additional results cannot settle the comparison. The guard skips those lookups. Inspect the skipped case in `local/canary.xml` or [compare both policies](README.md) for the arithmetic.

| Input | Verdict | JUnit result | Exit |
| --- | --- | --- | ---: |
| `budget.json` or `missing.json` | HOLD | Skipped | 3 |
| `retry.json` | STOP | Failure | 4 |
| `promote.json` | PROMOTE | Pass | 0 |
| Invalid or unreadable window | No verdict | Error | 2 |

The command calls the same evaluator as `assess` with the retry schedule and the guard enabled. Each lookup replays a scripted reply. PROMOTE covers one failure-rate comparison. Keep sample size checks, latency limits and deployment approval separate. No step changes traffic.

## Review a completed window

Use the [input contract](../../docs/contract.md) to prepare a private window. Freeze assignment counts independently of the outcome log. To use only observed results, omit `lookups` and set `max_per_epoch` to zero. Invalid input produces an error case if the report can be created. An existing or unwritable destination returns 2 without reporting a verdict.

Use a clean workspace and collect just this run's XML file, including on nonzero exits. Keep one window per report collection. The test name stays constant across builds, so [GitLab can ignore duplicate cases](https://docs.gitlab.com/ci/testing/unit_test_reports/). The XML records the result and local evaluation duration. It omits input paths, identifiers and raw records. Even a verdict may be sensitive. Keep the window private and check sharing permissions before publishing a report.

## GitLab CI and Jenkins

Run a separate test job in a clean checkout with Python 3.11 or later on a Unix runner. Start with synthetic data and keep deployment steps out of the trial. Expect the test viewer to show a skipped case and the job to fail with exit 3. The comparison is unresolved. Try `promote.json` or `retry.json` in separate jobs to see a pass or a failure.

### GitLab CI

Use this example in a test pipeline. The [JUnit report](https://docs.gitlab.com/ci/testing/unit_test_reports/) supplies the test view. The command’s exit code determines the job result. GitLab uploads report artifacts even for failed jobs.

```yaml
check_canary:
  stage: test
  script:
    - mkdir -p local
    - python3 -B -m examples.ci.junit canary_evidence/samples/budget.json --junit "local/canary-$CI_JOB_ID.xml"
  artifacts:
    when: always
    reports:
      junit: "local/canary-$CI_JOB_ID.xml"
```

### Jenkins

Place this stage within `stages` in a Declarative Pipeline with the source checked out on the agent. The [JUnit plugin](https://www.jenkins.io/doc/pipeline/steps/junit/) reads the report even if the shell step fails. Keep the nonzero exit visible.

```groovy
stage('Review canary') {
    steps {
        sh 'mkdir -p local'
        sh 'python3 -B -m examples.ci.junit canary_evidence/samples/budget.json --junit "local/canary-$BUILD_NUMBER.xml"'
    }
    post {
        always {
            junit testResults: "local/canary-${env.BUILD_NUMBER}.xml", skipPublishingChecks: true
        }
    }
}
```

Collect only the current job’s XML. Run one comparison per job and keep real inputs out of shared pipelines unless explicitly authorized. The examples never upload raw inputs.

## Report an independent evaluation

Before running, privately record the decision you would make using your current tools. Use a completed rollout you are allowed to review. Record whether a missing result could change the decision, help with diagnosis, or neither. If assignment counts are unavailable, that is a useful finding.

[Share a short observation](https://github.com/manpreet712/canary-evidence-toolkit/issues/new?template=trial.yml) if you choose. Include the commit, where you ran the check, the expected and actual result, and what changed or stayed the same. Distinguish a supplied example from your own case and repeat use. Report any connection to the project in general terms. Negative results and blockers are welcome. Public reports should omit raw files, identifiers, employer details and private metrics.

OpenAI ChatGPT and Codex assisted with this example, documentation and tests.
