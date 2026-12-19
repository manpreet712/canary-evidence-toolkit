# Window contract

For exact counts without request IDs, use the [aggregate CSV contract](../examples/counts/README.md). That path accepts only window, mix, threshold and expected in the JSON configuration, plus one count row per arm and route. It reports a single interval without recovery or scheduling.

## Request-level window

Request-level inputs are UTF-8 JSON objects. Supply a single immutable window and its own outcome ledger. The combination of service, rollout revision, step and time range should identify a window unambiguously. Scope one ID to one assigned request in the window.

| Field | Required value |
| --- | --- |
| window | Nonempty name copied on every row |
| mix | Object keyed by route. Nonnegative exact weights sum to 1. |
| threshold | Allowed candidate excess, from −1 to 1 in rate units |
| expected | Both control and candidate, each with every route and a positive integer assignment count |
| assignments | Rows containing window, id, arm and route. IDs are unique across both arms. |
| observations | Rows containing window, id and failed. Omit unknown outcomes. |
| max_per_epoch | Optional integer 0–8, default 0. Overall limit is twice this value. |
| lookups | Optional list of scripted replies containing window, id, epoch and failed. Default empty. |

Route names, window names and request IDs must be printable strings of 1–128 characters without edge whitespace. Use integers or quoted decimals and fractions for rates, such as 1, "0.005" or "1/200". Each numeric part may have up to 32 digits. Exponents and JSON floating-point numbers are rejected. A failure label must be an integer 0 for success or 1 for failure. A lookup may also use null to indicate an unavailable record. A missing scripted reply has the same effect. Epochs 0 and 1 are chances to read a record. No number of seconds is implied.

The parser rejects unknown fields, duplicate JSON names, repeated assignments, repeated observations, repeated ID and epoch pairs, unassigned IDs, inconsistent labels, wrong windows and missing or inconsistent counts. Even unused scripted replies must be consistent. Metadata can still be wrong if both the expected counts and the assignment log omit the same traffic. Establish integrity upstream.

## CSV intake

Use these header rows exactly, in order. A blank lookup label means unavailable. Do not leave an observation label blank. Omit the row when no outcome was recorded.

| File | First line |
| --- | --- |
| assignments.csv | window,id,arm,route |
| observations.csv | window,id,failed |
| lookups.csv | window,id,epoch,failed |

The configuration JSON contains only window, mix, expected, threshold and optionally max_per_epoch. The conversion command prints the entire resulting fixture with IDs. Use a fresh local output filename. Shell redirection may truncate an existing file. Treat rejected input as unusable. For production-shaped data, remove unnecessary personal information and verify authorization before any use. Keep private trial files out of source control.

## Scheduling

Let k equal max_per_epoch. Ties use ordinary Python string ordering. Padding numeric components with zeros makes lexical order match numeric order. All schedules consider only initially missing IDs on positive-weight routes. They stop at the first definite answer.

| Schedule | Epoch 0 | Epoch 1 |
| --- | --- | --- |
| now | Up to 2k distinct IDs | None |
| wait | None | Up to 2k distinct IDs |
| fresh | Up to k distinct IDs | Up to k unused IDs |
| retry | Up to k distinct IDs | Retry earlier misses once, then unused IDs, up to k total |

The two-wave schedules never transfer spare early slots into the later wave. The optimistic guard counts every as-yet-unresolved ID, including misses which a schedule may no longer retry. It can allow a read that the schedule cannot use productively. It never relies on the contents of an unread reply for its arithmetic. The fixture undergoes complete validation before evaluation.

## Interpreting a report

The assess command reads a filename or a single dash for standard input. Fields initial and final include lower, upper, decision, unresolved and cells. The counts object records limit, calls, hits and misses. A zero response is still a hit. Each attempt records the epoch, observed label or null and resulting interval. Request IDs appear only with --trace, but the report still contains the window and route names.

| Reason | Meaning |
| --- | --- |
| decided | The evidence establishes a pass or stop. |
| observations_only | No read budget was supplied and the verdict remains open. |
| insufficient_budget | Even perfect remaining reads cannot settle this comparison. |
| budget_spent | The attempt limit was reached. |
| no_eligible_reads | No further ID is available to the selected schedule. |

The compare command repeats the same simulated window with the guard on and off. Its JSON array omits request IDs, route names and the window identifier. Even aggregate endpoints may be sensitive. A baseline/guard disagreement raises an internal error. Any unexpected command failure requires investigation and must never authorize promotion.
