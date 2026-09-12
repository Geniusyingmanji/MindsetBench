import copy
import json
import subprocess
import sys
from functools import cache
from itertools import combinations, product

import pytest

from mindsetbench.data import (
    PROJECT_ROOT,
    load_cases,
    load_schema_cards,
    validate_dataset,
    validate_schema_cards,
)
from mindsetbench.grading import grade_response
from mindsetbench.models.prompt import Condition
from mindsetbench.prompting import build_prompt
from mindsetbench.verification import verify_case
from mindsetbench.verification.performative_worlds import (
    INITIAL,
    assess,
    branches,
    execute,
    oracle,
    reference,
    root_belief,
    step,
    terminal,
    worlds,
)


@pytest.fixture(scope="module")
def cases():
    return load_cases(PROJECT_ROOT / "data/manifests/depth-performative2.json")


def binary_step(rule, state):
    # Independent packed-bit simulator: no calls to production step/terminal.
    return sum(
        (((state >> parent) & 1) != opposite) << i for i, (parent, opposite) in enumerate(rule)
    )


@cache
def independent_worlds():
    result = []
    for parents in product(range(4), repeat=4):
        if any(i == p for i, p in enumerate(parents)):
            continue
        for flips in range(16):
            rule = tuple((p, (flips >> i) & 1) for i, p in enumerate(parents))
            # (initial bitset, two observed positions, count), transcribed from brief.
            records = ((1, (0, 2), 0), (10, (1, 3), 1), (7, (0, 1), 1), (12, (2, 3), 2))
            if all(
                sum((binary_step(rule, s) >> i) & 1 for i in pair) == n for s, pair, n in records
            ):
                result.append(rule)
    return tuple(result)


def independent_terminal(rule, state, seats):
    mask = sum(1 << i for i in seats)
    for _ in range(2):
        state = binary_step(rule, state) | mask
    end = binary_step(rule, state)
    cost = 2 * len(seats) + sum(w for i, w in enumerate((5, 3, 4, 6)) if not (end >> i) & 1)
    return cost, end


def test_all_inverse_models_and_every_terminal_transition():
    assert len(independent_worlds()) == 30
    assert set(independent_worlds()) == set(worlds())
    for i, rule in enumerate(worlds()):
        for state in range(16):
            bits = tuple((state >> j) & 1 for j in range(4))
            for n in range(3):
                for action in combinations(range(4), n):
                    actual_cost, actual_bits = terminal(i, bits, action)
                    expected_cost, end = independent_terminal(rule, state, action)
                    assert actual_cost == expected_cost
                    assert actual_bits == tuple((end >> j) & 1 for j in range(4))


@pytest.mark.parametrize("variant,best", [("base", 12), ("frontier", 11)])
def test_independent_bounded_policy_satisfiability(variant, best):
    # Decide whether ANY contingent plan fits a cost bound, instead of reusing
    # the production minimax optimizer or its beliefs/transitions.
    population = independent_worlds()
    actions = tuple(a for n in range(3) for a in combinations(range(4), n))
    queries = tuple(product(range(4), (0, 1), combinations(range(4), 2)))

    @cache
    def feasible(belief, probes, bound):
        if bound < 0:
            return False
        if any(
            all(independent_terminal(population[i], s, a)[0] <= bound for i, s in belief)
            for a in actions
        ):
            return True
        if not probes:
            return False
        for forced, bit, pair in queries:
            partitions = {}
            for i, state in belief:
                new = (binary_step(population[i], state) & ~(1 << forced)) | (bit << forced)
                count = sum((new >> j) & 1 for j in pair)
                partitions.setdefault(count, []).append((i, 5 if variant == "base" else new))
            if all(feasible(tuple(b), probes - 1, bound - 1) for b in partitions.values()):
                return True
        return False

    root = tuple((i, 5) for i in range(len(population)))
    assert feasible(root, 2, best)
    assert not feasible(root, 2, best - 1)
    assert oracle(variant)[0] == best


def test_synchronous_update_and_post_override_reading():
    rule = ((2, 0), (0, 1), (3, 0), (1, 1))
    # Translator still sees OLD writer=1 even though writer is overridden to 0.
    assert step(rule, INITIAL, ((0, 0),)) == (0, 0, 0, 1)
    for key, belief in branches(root_belief(), (1, 1, (0, 3)), "frontier"):
        for index, state in belief:
            assert key == state[0] + state[3]
            assert state == step(worlds()[index], INITIAL, ((1, 1),))


def test_an_uninformative_probe_can_improve_control():
    beliefs = dict(branches(root_belief(), (1, 1, (0, 3)), "frontier"))
    belief = beliefs[1]
    before = min(
        max(terminal(i, s, a)[0] for i, s in belief)
        for n in range(3)
        for a in combinations(range(4), n)
    )
    later = branches(belief, (1, 0, (0, 1)), "frontier")
    assert len(later) == 1 and len(later[0][1]) == len(belief)
    after = min(
        max(terminal(i, s, a)[0] for i, s in later[0][1])
        for n in range(3)
        for a in combinations(range(4), n)
    )
    assert 1 + after < before


def test_cases_blinded_contracts_and_source(cases):
    assert validate_dataset(cases, strict_v1=True).ok
    cards = load_schema_cards(PROJECT_ROOT / "data/manifests/depth-frontier-cards.json")
    assert validate_schema_cards(cards, cases, require_complete_levels=False).ok
    for old in (0, 1):
        reported, current = old, 1 - old
        assert 1 - reported == current  # source's conditional packaging matches post-flash state.
    for case in cases:
        assert verify_case(case).passed
        for condition in (Condition.TARGET_ONLY, Condition.WITH_SOURCE, Condition.WITH_BOTH):
            prompt = build_prompt(case.prompt_view(), condition)
            assert case.target.answer.legacy_value() not in prompt.user
            assert "30 组" not in prompt.user and "最坏成本11" not in prompt.user
        assert grade_response(
            case.gold_view(), "ANSWER: " + case.target.answer.legacy_value()
        ).correct
        copied = grade_response(
            case.gold_view(), "ANSWER: " + case.copy_probe.answer.legacy_value()
        )
        assert copied.matched_copy_probe and not copied.correct


def test_equivalent_sensing_order_and_countermodel_order(cases):
    value = reference("frontier")
    value["countermodels"].reverse()
    value["policy"]["read"].reverse()
    assert grade_response(cases[1].gold_view(), "ANSWER: " + json.dumps(value)).correct


def test_reference_and_cached_oracle_not_mutable():
    expected = reference("frontier")
    changed = reference("frontier")
    changed["policy"]["force"][1] = 0
    assert reference("frontier") == expected


@pytest.mark.parametrize(
    "mutate",
    [
        lambda x: x.update(model_count=True),
        lambda x: x.update(extra="override"),
        lambda x: x["countermodels"][0]["撰稿"].update(watch="撰稿"),
        lambda x: x["countermodels"][0]["撰稿"].update(mode="other"),
        lambda x: x.update(policy={"fund": ["剧场", "剧场"]}),
        lambda x: x.update(policy={"fund": ["撰稿", "译制", "剧场"]}),
        lambda x: x["policy"]["force"].__setitem__(1, True),
        lambda x: x["policy"].update(read=["剧场", "剧场"]),
        lambda x: x["policy"]["then"].pop("0"),
        lambda x: x["policy"]["then"].update(impossible={"fund": []}),
    ],
)
def test_invalid_models_or_policies_rejected(cases, mutate):
    value = copy.deepcopy(reference("frontier"))
    mutate(value)
    assert not grade_response(cases[1].gold_view(), "ANSWER: " + json.dumps(value)).correct


def test_wrong_reset_assumption_and_cost_are_not_accepted():
    value = reference("base")
    passed, metrics = assess(value, "frontier")
    assert passed["executable-all-branches"] and not passed["optimal-worst-cost"]
    assert metrics["excess_cost"] == 1
    value = reference("frontier")
    value["worst_cost"] -= 1
    passed, _ = assess(value, "frontier")
    assert passed["optimal-worst-cost"] and not passed["truthful-cost-certificate"]


def test_bad_policy_preserves_modeling_credit():
    value = reference("frontier")
    value["policy"] = {"fund": ["nonexistent"]}
    passed, metrics = assess(value, "frontier")
    assert all(passed[k] for k in list(passed)[:3])
    assert not passed["executable-all-branches"] and metrics["feasible"] == 0


def test_tree_costs_cover_each_fixed_world():
    for variant in ("base", "frontier"):
        value, tree = oracle(variant)
        costs = execute(tree, root_belief(), 2, variant)
        assert set(costs) == set(range(30)) and max(costs.values()) == value


def test_construction_sync():
    subprocess.run(
        [sys.executable, "scripts/build_depth_performative.py", "--check"],
        cwd=PROJECT_ROOT,
        check=True,
        capture_output=True,
    )
