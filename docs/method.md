# What can still change a decision?

Fix the assignment list before evaluating outcomes. Choose the binary failure definition, reference traffic mix and maximum excess rate before inspecting results. Determine whether your unit is an individual attempt or an end-user operation and use it consistently.

For an arm and route with n assigned requests, f observed failures and u missing statuses, the minimum failure rate is f/n and the maximum is (f+u)/n. Multiply each comparison by the same target route share w on both arms and add across routes.

- Lower endpoint L uses the candidate minimum minus the control maximum.
- Upper endpoint U uses the candidate maximum minus the control minimum.

These are attainable extrema when each missing status could be either binary label. A verified candidate failure or control success raises L. A verified candidate success or control failure lowers U. Each movement is w/n using the assigned count in that arm and route. A miss consumes a call while leaving both endpoints fixed.

## When to end recovery

For a HOLD with b slots left, add the b largest absolute weights among distinct unresolved requests. Call that sum M. Use all remaining weights if fewer than b remain. If L + M ≤ threshold and U − M > threshold, keep HOLD and end retrieval. At most one status can be returned per call. Even a favorable sequence of reads cannot raise the lower end or lower the upper end by more than M. This is why a lower-end tie permits early exit while an upper-end tie can still permit a pass.

This proof assumes a closed window and serial calls, with no in-flight work or unsolicited outcomes. Reconsider it if one call returns a batch, the scope changes or the goal is to collect evidence for diagnosis. A false return from cannot_resolve only means the optimistic test has not ruled out a decision.

The budget sample starts with five unknowns per arm out of six assigned each. The initial interval is [−5/6, 5/6]. Each request weighs 1/6. Four calls can move one end by at most 4/6. The lower end remains below the limit, and the upper end remains above it. The baseline collects four useful observations for diagnosis. The guard saves the four calls and leaves a wider HOLD.

## What the result means

These bounds apply to the assigned requests. They carry no confidence level and offer no protection against future traffic, unobserved assignments, identity errors or arbitrary stopping of a statistical test. They can be used alongside a controller that already owns release authority. A comparison may pass while both versions violate the absolute service objective.

## Related work

- [Google SRE Workbook on canary releases](https://sre.google/workbook/canarying-releases/)
- [Coppock and colleagues on missing outcomes and follow-up measurement](https://doi.org/10.1017/pan.2016.6)
- [Gkenosis and colleagues on weighted score classification](https://doi.org/10.4230/LIPIcs.ESA.2018.36)
- [Gupchup and colleagues on telemetry loss](https://www.microsoft.com/en-us/research/publication/trustworthy-experimentation-under-telemetry-loss/)
- [Lindon and colleagues on sequential regression detection](https://arxiv.org/abs/2205.14762)
