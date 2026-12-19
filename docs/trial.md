# A five-minute independent trial

Use the supplied fixtures only. Keep the output local. Participation is voluntary and nothing is transmitted.

1. Run the demo from the README and note the version with python3 -m canary_evidence --version.
2. In retry.json, identify which result supplied evidence for a stop. What would you do if the control status remained unavailable?
3. Compare promote.json and retry.json. The only changed label is the later candidate outcome. Check the two different verdicts.
4. Compare budget.json with and without the guard. Would you still collect the extra records for diagnosis? Which incident or rollout condition would justify doing that?
5. For a counterexample, use a copy of a sample and remove one assignment without changing its expected count. The evaluator must reject the input. Use a fresh copy for each modification.

## Optional report

[Open the public feedback form](https://github.com/manpreet712/canary-evidence-toolkit/issues/new?template=trial.yml) if you would like to share a short, synthetic example.

Record your Python version, operating system family, toolkit version, sample, expected outcome, observed outcome, and what you found useful or confusing. Note if the method cannot apply because you lack independent denominator counts. For a defect, supply the smallest synthetic reproduction you can.

If you share a report, remove all private identifiers and operational details first. Do not attach real ledgers, API responses or environment files. Label a sample-only trial accurately. It does not establish adoption in a live service.
