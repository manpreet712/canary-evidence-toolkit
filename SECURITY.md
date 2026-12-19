# Canary Evidence Toolkit security policy

The supported toolkit release is [v0.2.0](https://github.com/manpreet712/canary-evidence-toolkit/releases/tag/v0.2.0). The [GitHub Action](https://github.com/manpreet712/canary-evidence-action/security) is versioned separately.

## Report privately

[Report a vulnerability to the toolkit maintainer](https://github.com/manpreet712/canary-evidence-toolkit/security/advisories/new). Include the version, affected command, expected behavior and potential impact. Use synthetic data. Keep production records, credentials and private links out of the report. Public issues and trial forms are visible to everyone.

## Review a rollout in CI

- Run the comparison in a separate job without deployment credentials or write permissions. Grant only `contents: read` if the job needs a checkout. Pin actions to reviewed full commit SHAs.
- Use exact counts from one closed window. Verify assignment totals independently of the outcome log. A matching count alone cannot establish that both sources covered the same requests.
- Keep raw windows private. CSV conversion emits request IDs, `--trace` can include them and counts JSON includes route labels. Review aggregate results before sharing summaries or artifacts.
- Preserve exit 3 for HOLD, even when JUnit shows a skipped test. Treat missing or invalid results as unresolved. A PROMOTE verdict covers one comparison and leaves deployment approval to the operator.
