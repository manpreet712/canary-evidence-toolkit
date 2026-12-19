# Canary evidence · Synthetic windows

**Report only.** A successful job means the report ran. Keep rollout approval separate.

Excess is the candidate failure rate minus the control rate at a fixed route mix. Counts combine both arms. A limit of 1/200 means 0.5 percentage points.

| Case | Policy | Reads | Known/assigned | Known failures | Missing | Excess range | Limit | Verdict |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | --- |
| retry | Baseline | 3 | 7/8 | 1 | 1 | [1/8, 1/4] | 1/200 | **STOP** |
| retry | Guard | 3 | 7/8 | 1 | 1 | [1/8, 1/4] | 1/200 | **STOP** |
| promote | Baseline | 3 | 7/8 | 0 | 1 | [-1/8, 0] | 1/200 | **PROMOTE** |
| promote | Guard | 3 | 7/8 | 0 | 1 | [-1/8, 0] | 1/200 | **PROMOTE** |
| missing | Baseline | 4 | 6/8 | 0 | 2 | [-1/8, 1/4] | 1/200 | **HOLD** |
| missing | Guard | 4 | 6/8 | 0 | 2 | [-1/8, 1/4] | 1/200 | **HOLD** |
| budget | Baseline | 4 | 6/12 | 0 | 6 | [-1/6, 5/6] | 1/200 | **HOLD** |
| budget | Guard | 0 | 2/12 | 0 | 10 | [-5/6, 5/6] | 1/200 | **HOLD** |

PROMOTE means even the upper bound meets the limit. STOP means the lower bound exceeds it. HOLD means the unknown outcomes could change the answer.

Both policies use the same retry schedule. The guard skips reads when the remaining budget cannot settle the verdict. Reads count simulated attempts, including unsuccessful lookups.

**Review the budget case.** Four extra reads reduce missing outcomes from ten to six. The verdict stays on HOLD. What diagnostic decision, if any, would justify those reads?
