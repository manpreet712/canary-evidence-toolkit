# Compare an Argo Rollouts analysis with a closed request window

Could missing outcomes change how you interpret a successful analysis? Run this
offline example from the repository root with Python 3.11+. It reads local
files only. It never contacts a cluster or changes a rollout.

```sh
python3 -B -m examples.argo.compare --sample
```

The [synthetic run](analysis.json) and [independent binding](binding.json)
use the toolkit's [exact-count example](../counts/README.md).

```json
{"argo_phase": "Successful", "evidence_decision": "HOLD", "lower": "0", "report_only": true, "threshold": "1/200", "unresolved": 2, "upper": "1/100"}
```

Argo reports `Successful` under its own analysis rules. The fixture supplies
that phase directly. The count analysis sees 398 successes out of 400
assignments. Two candidate checkout outcomes are unknown. At a checkout
weight of 1/4, both failing could add (1/4) × (2/50) = 1/100 to the failure
rate. The interval crosses the 1/200 limit, so the toolkit reports `HOLD`.
Investigate whether the two outcomes were available to the original analysis.
The phase alone cannot answer that question.

**Exit 0 means the comparison ran.** This includes `Failed`, `Error`,
`Inconclusive`, `HOLD` and `STOP` results. Never use this command as a
deployment gate. Incomplete runs, mismatches and invalid inputs return 2
without a report.

## Try one private comparison

1. Record the [run UID](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/#uids)
   and window together in an independent allocation record before reviewing
   results. Verify cluster, revisions, arms, routes, request population and
   interval upstream. Skip ambiguous matches, including analyses spanning
   several windows. A matching label cannot prove shared membership.
2. Use a private directory. Project an authorized local AnalysisRun export
   down to the four fields below. Keep the raw export, UIDs and binding
   private. Opaque aliases work if applied consistently to both inputs.

   ```sh
   jq '{apiVersion,kind,metadata:{uid:.metadata.uid},status:{phase:.status.phase}}' run.json > analysis.json
   ```

3. Export the allocation record as `binding.json` with only `analysisRunUID`
   and `window`. Prepare the [plan and CSV](../counts/README.md) from an
   independent assignment ledger and deduplicated final outcomes. Argo
   measurement counts describe checks, so they cannot supply request totals.
4. From the checkout, replace these four fixture paths with your private paths.

   ```sh
   python3 -B -m examples.argo.compare examples/argo/analysis.json examples/argo/binding.json \
     canary_evidence/samples/counts/config.json canary_evidence/samples/counts/window.csv
   ```

The reader accepts only the [completed AnalysisRun phases](https://github.com/argoproj/argo-rollouts/blob/0c1c2cd923e07bb3b64cd8f3c0d61d8a66198d32/pkg/apis/rollouts/v1alpha1/analysis_types.go#L203-L225)
on `argoproj.io/v1alpha1` resources. See [Argo's analysis guide](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/)
for controller behavior. This synthetic replay does not simulate that controller.
