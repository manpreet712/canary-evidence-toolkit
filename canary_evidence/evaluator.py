# SPDX-License-Identifier: Apache-2.0
"""Serial replay. Reading a fixture can never issue a network request."""

from collections import Counter
from fractions import Fraction

from .core import cannot_resolve, interval
from .schema import validate

SCHEDULES = ("now", "wait", "fresh", "retry")


def _waves(order, limit, schedule, missed):
    if schedule in ("now", "wait"):
        yield int(schedule == "wait"), order[:2 * limit]
    else:
        yield 0, order[:limit]
        new = order[limit:]
        yield 1, (missed + new if schedule == "retry" else new)[:limit]


def evaluate(data, *, schedule="retry", guard=True, trace=False):
    """Assess one trusted, sealed window. Return a JSON-compatible report.

    With max_per_epoch omitted, this only evaluates the recorded observations.
    The trace option adds opaque request IDs, which may be sensitive.
    """
    if schedule not in SCHEDULES:
        raise ValueError("unknown schedule")
    if type(guard) is not bool or type(trace) is not bool:
        raise ValueError("guard and trace must be booleans")
    mix, threshold, assignments, known, replies = validate(data)
    limit = data.get("max_per_epoch", 0)
    initial = current = interval(mix, threshold, assignments, known)
    sizes = Counter(assignments.values())
    pending = {key: mix[cell[1]] / sizes[cell] for key, cell in assignments.items()
               if key not in known and mix[cell[1]]}
    order = sorted(pending)
    attempts, missed = [], []
    cut = False
    for epoch, queue in _waves(order, limit, schedule, missed):
        for key in queue:
            if current["decision"] != "HOLD":
                break
            left = 2 * limit - len(attempts)
            if guard and cannot_resolve(Fraction(current["lower"]), Fraction(current["upper"]),
                                        threshold, pending.values(), left):
                cut = True
                break
            label = replies.get((epoch, key))
            if label is None:
                if epoch == 0:
                    missed.append(key)
            else:
                known[key] = label
                del pending[key]
                current = interval(mix, threshold, assignments, known)
            event = dict(epoch=epoch, failed=label, lower=current["lower"],
                         upper=current["upper"], decision=current["decision"],
                         unresolved=current["unresolved"])
            if trace:
                event["id"] = key
            attempts.append(event)
        if cut or current["decision"] != "HOLD":
            break
    hits = len(known) - len(data["observations"])
    if current["decision"] != "HOLD":
        reason = "decided"
    elif cut:
        reason = "insufficient_budget"
    elif not limit:
        reason = "observations_only"
    elif len(attempts) == 2 * limit:
        reason = "budget_spent"
    else:
        reason = "no_eligible_reads"
    return dict(window=data["window"], schedule=schedule, guard=guard,
                threshold=str(threshold), mix={k: str(v) for k, v in mix.items()},
                initial=initial, attempts=attempts, final=current, reason=reason,
                counts=dict(limit=2 * limit, calls=len(attempts), hits=hits,
                            misses=len(attempts) - hits))


def compare(data):
    """Compare all four schedules. Emit counts and endpoints without identifiers."""
    results = []
    for schedule in SCHEDULES:
        base = evaluate(data, schedule=schedule, guard=False)
        guarded = evaluate(data, schedule=schedule)
        a, b = base["final"], guarded["final"]
        if a["decision"] != b["decision"] or (a["decision"] != "HOLD" and
                                              base["attempts"] != guarded["attempts"]):
            raise RuntimeError("replay disagrees with the baseline")
        results.append(dict(schedule=schedule, decision=b["decision"],
                            base_calls=base["counts"]["calls"],
                            guarded_calls=guarded["counts"]["calls"],
                            base_range=[a["lower"], a["upper"]],
                            guarded_range=[b["lower"], b["upper"]],
                            wider_hold=(a["lower"], a["upper"]) != (b["lower"], b["upper"]),
                            reason=guarded["reason"]))
    return results
