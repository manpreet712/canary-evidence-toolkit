# Assess a canary from exact counts

A dashboard shows 398 successes and no failures. The assignment ledger shows 400 requests. Could the two unseen checkout outcomes change the recommendation?

Use the [JSON plan](../../canary_evidence/samples/counts/config.json) and [counts CSV](../../canary_evidence/samples/counts/window.csv) from the same closed window. With the wheel installed, run `canary-evidence counts --sample`. From a checkout, the equivalent command is

```sh
python3 -m canary_evidence counts canary_evidence/samples/counts/config.json canary_evidence/samples/counts/window.csv --json
```

**Expect HOLD and exit 3.** Both arms have 150 browse and 50 checkout assignments. The target route mix is 75% browse and 25% checkout. Only 48 of the 50 candidate checkout results are known. If both missing requests failed, the excess failure rate could be (1/4) × (2/50) = 1/100. The limit is 1/200.

Keep the plan fixed. In a private copy, change only the final candidate checkout row.

| Assigned | Observed | Failed | Possible excess | Decision | Exit |
| ---: | ---: | ---: | --- | --- | ---: |
| 50 | 48 | 0 | 0 to 1/100 | HOLD | 3 |
| 50 | 49 | 0 | 0 to 1/200 | PROMOTE | 0 |
| 50 | 50 | 2 | 1/100 to 1/100 | STOP | 4 |
| 50 | 51 | 0 | Invalid counts | No verdict | 2 |

A pass at equality applies only to this finite set of requests. Keep sampling uncertainty, service health and deployment approval separate.

## Map an existing metrics export

1. Fix the window boundaries, revisions, route mix, failure definition and allowed excess. Freeze `expected` from an independent assignment ledger for that window. Use the same unit throughout, for example one logical request with a single final outcome.
2. Export one row per `window,arm,route` using the exact header `window,arm,route,assigned,observed,failed`. Include both control and candidate on every route, including zero-weight routes. Use sanitized route labels. Label the window with the same opaque value throughout.
3. Count distinct assignments, the subset with a known binary outcome, and the failures within that subset. Keep unknown outcomes out of `observed`. A row with positive assignments and zero observations is valid. A missing row or a route with no assignments requires a new assessment.
4. Verify event membership, deduplication, retries, resets, time boundaries and the completeness of the assignment source upstream. The checker can compare totals. It cannot tell whether two equal totals describe the same requests.

For Prometheus-style data, use exact final totals from a window-aware exporter grouped by the three labels. A sealed per-window gauge can work if you can verify that each value is final and each source contributes once. [Prometheus `increase()`](https://prometheus.io/docs/prometheus/latest/querying/functions/#increase) extrapolates over the selected range and can yield fractions. Avoid rounding estimates or converting rates into counts. Even an integer estimate does not establish exact membership. If exact totals are unavailable, leave the window unscored. This command makes no Prometheus queries.

## Run with your files

Use UTF-8 JSON and CSV. The JSON has exactly `window`, `mix`, `threshold` and `expected`, with the same [rate and weight rules](../../docs/contract.md) as the request-level evaluator. Each count must use 1 to 32 decimal digits without a sign, padding, fraction, exponent or whitespace. Require `0 <= failed <= observed <= assigned` and a positive `assigned` matching the ledger. Invalid inputs produce exit 2 without a verdict.

```sh
canary-evidence counts config.json window.csv
canary-evidence counts config.json window.csv --json
```

The text summary omits route names. JSON includes arm and route labels, assigned counts, failures and missing counts. Treat the results as potentially sensitive. To keep the verdict in CI, see [JUnit reporting](../ci/JUNIT.md).

```python
from canary_evidence import assess_csv

result = assess_csv("config.json", "window.csv")
print(result["decision"], result["lower"], result["upper"])
```

For data already in memory, pass a configuration dictionary and an iterable of row dictionaries with integer counts to `assess_counts(config, rows)`. Memory scales with the number of arm and route pairs. The bounds match the request-level assessment before lookups. Counts cannot identify missing requests or replay retries and retrieval budgets. Use the [request-level workflow](../../README.md#bring-a-window-of-your-own) for that question.
