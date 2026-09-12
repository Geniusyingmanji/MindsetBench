"""Read-only, independently simulated witnesses for a frozen performative run.

The packed-bit transition model is transcribed from the public v1 contract, not
imported from the production grader. No model answer is executed as code. Emit
JSON to stdout; save it with apply_patch. Original SQLite grades stay untouched.
"""

import argparse
import hashlib
import json
from functools import cache
from itertools import combinations, product

from summarize_depth_calibration import summarize

from mindsetbench.data import load_cases
from mindsetbench.grading.artifact import parse_artifact
from mindsetbench.verification import verify_case

NAMES = ("撰稿", "译制", "剧场", "志愿")
INITIAL = 5  # Bit i corresponds to NAMES[i]; writer and theatre participate.
ACTIONS = tuple(a for n in range(3) for a in combinations(range(4), n))
QUERIES = tuple(product(range(4), (0, 1), combinations(range(4), 2)))


def advance(rule, state):
    return sum(
        (((state >> parent) & 1) != opposite) << i for i, (parent, opposite) in enumerate(rule)
    )


def names(state):
    return [name for i, name in enumerate(NAMES) if (state >> i) & 1]


@cache
def population():
    result = []
    for parents in product(range(4), repeat=4):
        if any(i == p for i, p in enumerate(parents)):
            continue
        for flips in range(16):
            rule = tuple((p, (flips >> i) & 1) for i, p in enumerate(parents))
            records = ((1, (0, 2), 0), (10, (1, 3), 1), (7, (0, 1), 1), (12, (2, 3), 2))
            if all(sum((advance(rule, s) >> i) & 1 for i in pair) == n for s, pair, n in records):
                result.append(rule)
    return tuple(result)


def finish(rule, state, seats):
    mask = sum(1 << i for i in seats)
    first = advance(rule, state) | mask
    second = advance(rule, first) | mask
    final = advance(rule, second)
    losses = {
        name: weight
        for i, (name, weight) in enumerate(zip(NAMES, (5, 3, 4, 6), strict=True))
        if not (final >> i) & 1
    }
    return {
        "before": names(state),
        "fund": [NAMES[i] for i in seats],
        "subsidy_cost": 2 * len(seats),
        "after_first_subsidized_update": names(first),
        "after_second_subsidized_update": names(second),
        "after_release_and_one_update": names(final),
        "absence_losses": losses,
        "terminal_cost": 2 * len(seats) + sum(losses.values()),
    }


@cache
def terminal_cost(index, state, seats):
    return finish(population()[index], state, seats)["terminal_cost"]


@cache
def feasible(belief, probes, bound, variant):
    """Independent bounded feasibility, not the production minimax recurrence."""
    if bound < 0:
        return False
    if any(all(terminal_cost(i, s, a) <= bound for i, s in belief) for a in ACTIONS):
        return True
    if not probes:
        return False
    for forced, bit, pair in QUERIES:
        groups = {}
        for i, state in belief:
            new = (advance(population()[i], state) & ~(1 << forced)) | (bit << forced)
            count = sum((new >> j) & 1 for j in pair)
            groups.setdefault(count, []).append((i, INITIAL if variant == "base" else new))
        if all(feasible(tuple(group), probes - 1, bound - 1, variant) for group in groups.values()):
            return True
    return False


@cache
def independent_optimum(variant):
    if variant not in {"base", "frontier"}:
        raise ValueError("unsupported variant")
    root = tuple((i, INITIAL) for i in range(len(population())))
    # A zero-query action supplies a finite upper bound; bisection is monotonic
    # because feasible means cost AT MOST bound, not cost exactly bound.
    low, high = (
        -1,
        min(max(terminal_cost(i, INITIAL, a) for i in range(len(population()))) for a in ACTIONS),
    )
    while high - low > 1:
        middle = (low + high) // 2
        if feasible(root, 2, middle, variant):
            high = middle
        else:
            low = middle
    return high


def replay(policy, rule, variant):
    state, probes, steps = INITIAL, 0, []
    tree = policy
    while "fund" not in tree:
        if probes == 2:
            raise ValueError("probe budget exceeded")
        forced_name, bit = tree["force"]
        forced = NAMES.index(forced_name)
        before = state
        natural = advance(rule, state)
        new = (natural & ~(1 << forced)) | (bit << forced)
        count = sum((new >> NAMES.index(n)) & 1 for n in tree["read"])
        state = INITIAL if variant == "base" else new
        steps.append(
            {
                "before": names(before),
                "natural_update_before_override": names(natural),
                "force": [forced_name, bit],
                "after_override": names(new),
                "read": tree["read"],
                "observation": count,
                "next_state": names(state),
                "reset_applied": variant == "base",
                "cost": 1,
            }
        )
        tree = tree["then"][str(count)]
        probes += 1
    final = finish(rule, state, tuple(NAMES.index(n) for n in tree["fund"]))
    return {
        "probe_steps": steps,
        "final_action": final,
        "probe_cost": probes,
        "total_cost": probes + final["terminal_cost"],
    }


def audit(database, experiment_id, dataset):
    cases = {case.id: case for case in load_cases(dataset)}
    for case in cases.values():
        if (
            case.target.evaluation is None
            or case.target.evaluation.kind != "performative-policy"
            or not verify_case(case).passed
        ):
            raise ValueError("audit supports only verified performative v1 cases")
    report = summarize(
        database,
        experiment_id,
        regrade_dataset=dataset,
        regrade_note="integrity-only: current grades must equal stored grades; no score revision",
    )
    if report["regrade"]["changed_trials"]:
        raise ValueError("grader drift: audit must not silently revise existing scores")
    report["integrity_check"] = report.pop("regrade")
    report["independent_audit"] = {
        "method": "packed-state replay and bounded policy feasibility, v1",
        "compatible_mechanisms": len(population()),
        "optimal_costs": {v: independent_optimum(v) for v in ("base", "frontier")},
        "static_theatre_policy_worst_cost": max(
            terminal_cost(i, INITIAL, (2,)) for i in range(len(population()))
        ),
        "grades_changed": False,
    }
    for trial in report["trials"]:
        scored = trial.pop("regraded_grade")
        trial.pop("stored_grade")
        if not scored["artifact_metrics"].get("feasible"):
            trial["independent_policy_audit"] = {"status": "not-replayed-invalid-or-missing-policy"}
            continue
        value = parse_artifact(trial["answer"])
        variant = cases[trial["case_id"]].target.evaluation.variant
        executions = [replay(value["policy"], rule, variant) for rule in population()]
        worst = max(x["total_cost"] for x in executions)
        if worst != scored["artifact_metrics"]["worst_cost"]:
            raise ValueError("independent execution disagrees with stored objective")
        best = independent_optimum(variant)
        if best != scored["artifact_metrics"]["oracle_cost"]:
            raise ValueError("independent optimum disagrees with stored optimum")
        index = next(
            i for i, execution in enumerate(executions) if execution["total_cost"] == worst
        )
        rule = population()[index]
        wrong_cost, suboptimal = value["worst_cost"] != worst, worst > best
        category = (
            "suboptimal-and-misreported"
            if wrong_cost and suboptimal
            else "misreported-cost-only"
            if wrong_cost
            else "suboptimal-policy"
            if suboptimal
            else "optimal-and-truthful"
        )
        trial["independent_policy_audit"] = {
            "status": "verified",
            "category": category,
            "claimed_worst_cost": value["worst_cost"],
            "actual_worst_cost": worst,
            "oracle_cost": best,
            "excess_cost": worst - best,
            "answer_sha256": hashlib.sha256(trial["answer"].encode()).hexdigest(),
            "witness_rule": {
                name: {"watch": NAMES[parent], "mode": "avoid" if flip else "follow"}
                for name, (parent, flip) in zip(NAMES, rule, strict=True)
            },
            "worst_execution": executions[index],
        }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    parser.add_argument("--experiment-id", required=True)
    parser.add_argument("--dataset", required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            audit(args.database, args.experiment_id, args.dataset), ensure_ascii=False, indent=2
        )
    )
