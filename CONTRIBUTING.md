# Contributing

[Share trial feedback](https://github.com/manpreet712/canary-evidence-toolkit/issues/new?template=trial.yml) if you tried the lab, used your own inputs or could not complete a review. Tell us what surprised you and what stayed the same. The form creates a public GitHub issue. Use only synthetic details and leave private records on your machine.

A small synthetic case that challenges the evidence assumptions is especially helpful. Describe the decision you expected, the budget and the actual result. Examples that remain unresolved are welcome.

Use Python 3.10 or newer. Run the sample matrix and the full test suite from the repository root.

```sh
python3 -m canary_evidence demo
python3 -m unittest discover -v
```

Include a regression test when changing decision logic. Preserve exact arithmetic, input validation, bounded calls and the absence of deployment side effects. Keep the runtime in the standard library. Do not include sensitive data, raw cluster output, employer information, credentials or identifiable request IDs.

For a local wheel build in a development environment with pip and setuptools 77 or later, run python3 -m pip wheel --no-build-isolation --no-deps --no-index . -w dist. The wheel includes the four fixtures. Command-line execution from source needs no build.

For a private test, return a sanitized summary to the person who invited you. Never paste credentials or private reports into a public issue.
