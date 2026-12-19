# Do we need another test, or a missing result?

**Release review for two fleet types** · Five minutes · Synthetic data only

A team expects 75% of requests on its standard fleet and 25% on a newer architecture. Every visible outcome is successful. Would you proceed? Record your answer before running the checks. Keep the original traffic mix in every comparison.

In its [June 2022 incident report](https://blog.cloudflare.com/cloudflare-outage-on-june-21-2022/), Cloudflare described a rollout that had reached busy sites before it reached a different architecture. That distinction inspired this coverage question. The invented route weights, threshold and request records below are unrelated to Cloudflare's traffic. The exercise neither reconstructs that incident nor implies adoption or endorsement.

## Compare four windows

Run each command separately from the toolkit root. Several commands deliberately return nonzero exit codes. Assess reports a decision or a validation error for one window. No command contacts a service.

```sh
python3 -B -m canary_evidence assess examples/coverage/unrepresented.json
python3 -B -m canary_evidence assess examples/coverage/unknown.json
python3 -B -m canary_evidence assess examples/coverage/success.json
python3 -B -m canary_evidence assess examples/coverage/failure.json
```

| What happened on the new candidate fleet? | Excess failure range | Result | What should the reviewer do? |
| --- | --- | --- | --- |
| No request was assigned | Undefined | Rejected, exit 2 | Collect a new window that covers both fleets. Check the assignment ledger. |
| One request was assigned, outcome missing | 0 to 25 percentage points | HOLD, exit 3 | Look up that request in an independent source. |
| The request succeeded | 0 | PROMOTE, exit 0 | This check passes. Keep other health checks and approvals. |
| The request failed | 25 percentage points | STOP, exit 4 | Escalate the candidate failure under the team's normal procedure. |

The threshold here is 0.5 percentage points. Each arm in the last three windows has three standard requests and one new-fleet request. Only the new candidate outcome varies. One failure in that cell contributes one quarter of the target mix. Recovering a missing outcome can resolve the comparison. Waiting for a record from a fleet that received no candidate traffic cannot help.

## Make the exercise useful

Ask which assignment source would prove that every required class was exposed. A class left out of the declared mix entirely can go undetected. Declare the expected classes in advance, verify the counts outside the outcome log and record the result in [DECISION.md](../../DECISION.md). Do not use this tiny exercise to infer reliability, causal effects or adequate sample size.

For the separate question of diagnostic effort, [review the summary job](../ci/README.md). Its budget example shows how four extra lookups can narrow uncertainty while leaving HOLD unchanged.
