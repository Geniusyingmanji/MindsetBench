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
from mindsetbench.verification.archive_worlds import (
    CLAIMS,
    EVENTS,
    GROUPS,
    HARD,
    QUERIES,
    RECORDS,
    archive_assess,
    archive_reference,
    compatible_order,
    execute_inquiry,
    histories,
    inquiry_oracle,
    next_available,
    repair_cost,
    split_query,
    story,
    story_set,
    withdrawn,
)


@pytest.fixture(scope="module")
def cases():
    return load_cases(PROJECT_ROOT / "data/manifests/depth-archive2.json")


def test_book_title_marks_preserve_provenance_identity(cases):
    value = archive_reference("base")
    value["withdraw"] = [f" 《{name}》 " for name in value["withdraw"]]
    assert grade_response(cases[0].gold_view(), "ANSWER: " + json.dumps(value)).correct


@pytest.mark.parametrize("name", ["《不存在》", "《报馆稿", "报馆稿》", "《《报馆稿》》"])
def test_unknown_or_unbalanced_title_marks_rejected(name):
    value = json.loads(json.dumps(archive_reference("base")))
    value["withdraw"][0] = name
    with pytest.raises(ValueError, match="provenance group"):
        archive_assess(value, "base")


def test_title_canonicalization_does_not_hide_duplicate_group():
    value = json.loads(json.dumps(archive_reference("base")))
    value["withdraw"].append(f"《{value['withdraw'][0]}》")
    with pytest.raises(ValueError, match="duplicated provenance group"):
        archive_assess(value, "base")


def test_independent_minimum_repair_via_acyclic_subsets():
    # Independent oracle: withdraw subsets of whole provenance groups, then
    # detect cycles and enumerate DAG linear extensions (not permutations).
    @cache
    def extensions(prefix, edges):
        remaining = set(EVENTS) - set(prefix)
        if not remaining:
            return (prefix,)
        ready = sorted(x for x in remaining if not any(b == x and a in remaining for a, b in edges))
        return tuple(order for node in ready for order in extensions((*prefix, node), edges))

    names = tuple(GROUPS)
    best = sum(cost for cost, _ in GROUPS.values())
    worlds, repairs = set(), set()
    for count in range(len(names) + 1):
        for removed in combinations(names, count):
            cost = sum(GROUPS[n][0] for n in removed)
            if cost > best:
                continue
            edges = tuple(
                sorted(
                    set(HARD)
                    | {edge for n, (_, es) in GROUPS.items() if n not in removed for edge in es}
                )
            )
            orders = extensions((), edges)
            if not orders:
                continue
            if cost < best:
                best, worlds, repairs = cost, set(), set()
            worlds.update(orders)
            repairs.add(frozenset(removed))
    assert best == 13 == histories()[0]
    assert worlds == set(histories()[1]) and len(worlds) == 53
    assert len(repairs) == 2
    assert repairs == {frozenset(withdrawn(w)) for w in histories()[1]}


def test_source_firmware_anchor_independently():
    worlds = []
    for x, y, z in product((0, 1), repeat=3):
        if (x + y + z) % 2 != 1:
            continue
        cost = int(not (x and y)) + int(bool(x or y)) + 2 * int(not z)
        worlds.append((cost, (x, y, z)))
    best = min(c for c, _ in worlds)
    assert best == 1
    assert {w for c, w in worlds if c == best} == {(0, 0, 1), (1, 1, 1)}


@pytest.mark.parametrize("variant,budget", [("base", 1), ("frontier", 2)])
def test_query_oracle_against_unpruned_search(variant, budget):
    # Keep every attainable score pair; no local lexicographic or Pareto pruning.
    @cache
    def brute(indices, left, available):
        result = {(len({story(histories()[1][i], variant) for i in indices}), 0)}
        if not left:
            return result
        for query in available:
            yes, no = split_query(indices, query)
            if not yes or not no:
                continue
            nxt = next_available(available, query, variant)
            for a, b in product(brute(yes, left - 1, nxt), brute(no, left - 1, nxt)):
                result.add((max(a[0], b[0]), 1 + max(a[1], b[1])))
        return result

    optimum = min(brute(tuple(range(53)), budget, QUERIES))
    assert optimum == (2, budget)
    oracle = inquiry_oracle(variant)
    assert (oracle.worst_story_count, oracle.worst_queries) == optimum
    assert execute_inquiry(oracle.tree, variant) == optimum


def test_irreducible_ambiguity_even_with_all_remaining_registers():
    observable = {}
    for order in histories()[1]:
        key = tuple(x for x in order if x in RECORDS)
        observable.setdefault(key, set()).add(story(order, "frontier"))
    # All register comparisons can agree while two exhibition narratives differ.
    assert max(map(len, observable.values())) == 2


def test_case_contracts_cards_and_prompt_separation(cases):
    assert validate_dataset(cases, strict_v1=True).ok
    cards = load_schema_cards(PROJECT_ROOT / "data/schema_cards/depth-abductive-inquiry-v1.yaml")
    assert validate_schema_cards(cards, cases, require_complete_levels=False).ok
    for case in cases:
        assert verify_case(case).passed
        assert grade_response(
            case.gold_view(), "ANSWER: " + case.target.answer.legacy_value()
        ).correct
        for condition in (Condition.TARGET_ONLY, Condition.WITH_SOURCE, Condition.WITH_BOTH):
            prompt = build_prompt(case.prompt_view(), condition)
            assert case.target.answer.legacy_value() not in prompt.user
            assert "53 份" not in prompt.user and "代价 13" not in prompt.user
        copied = grade_response(
            case.gold_view(), "ANSWER: " + case.copy_probe.answer.legacy_value()
        )
        assert copied.matched_copy_probe and not copied.correct


def test_generated_dataset_sync():
    subprocess.run(
        [sys.executable, "scripts/build_depth_archive.py", "--check"],
        cwd=PROJECT_ROOT,
        check=True,
        capture_output=True,
    )


def test_alternative_optimal_worlds_and_reversed_query_are_accepted(cases):
    value = archive_reference("base")
    value["order"] = histories()[1][-1]
    value["withdraw"] = list(reversed(withdrawn(value["order"])))
    for name, item in value["claims"].items():
        a, b = CLAIMS[name]
        for truth, key in ((True, "true_world"), (False, "false_world")):
            if item[key] is not None:
                item[key] = next(
                    o for o in reversed(histories()[1]) if (o.index(a) < o.index(b)) == truth
                )
    tree = value["inquiry"]
    tree["ask"].reverse()
    tree["yes"], tree["no"] = tree["no"], tree["yes"]
    assert grade_response(cases[0].gold_view(), "ANSWER: " + json.dumps(value)).correct


def test_double_counting_clauses_or_copies_is_not_the_protocol():
    # In this legal chronology a group can have multiple false sentences; its
    # withdrawal cost must still be paid only once.
    order = ("封港", "登报", "罢工", "请愿", "调停", "撤令", "复工", "赔付")
    rank = {x: i for i, x in enumerate(order)}
    clause_cost = sum(
        cost for cost, pairs in GROUPS.values() for a, b in pairs if rank[a] > rank[b]
    )
    assert compatible_order(order) and clause_cost > repair_cost(order)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda v: v.update(cost=True),
        lambda v: v.update(order=["罢工"] * 8),
        lambda v: v.update(withdraw=["海关簿", "海关簿"]),
        lambda v: v["claims"]["诉求先行"].update(status="true"),
        lambda v: v["claims"]["诉求先行"].update(false_world=None),
        lambda v: v.update(cost=0),
        lambda v: v.update(override=True),
    ],
)
def test_invalid_reconstructions_never_pass(cases, mutate):
    value = copy.deepcopy(archive_reference("base"))
    mutate(value)
    assert not grade_response(cases[0].gold_view(), "ANSWER: " + json.dumps(value)).correct


def test_query_order_and_destroyed_records_matter():
    value = archive_reference("frontier")
    first = value["inquiry"]
    assert first["ask"] == ["封港", "登报"]
    # Starting with the mediator comparison destroys the newspaper register.
    bad = {"ask": ["封港", "调停"], "yes": first, "no": first}
    with pytest.raises(ValueError, match="destroyed"):
        execute_inquiry(bad, "frontier")
    # Both endpoints are read before the simultaneous destruction applies.
    assert not any("登报" in q for q in next_available(QUERIES, ("登报", "调停"), "frontier"))


def test_leaf_omission_and_overclaim_do_not_hide_behind_valid_repair():
    value = archive_reference("frontier")
    value["inquiry"]["yes"]["possible"].pop()
    passed, metrics = archive_assess(json.loads(json.dumps(value)), "frontier")
    assert passed["minimum-repair"] and passed["countermodel-witnesses"]
    assert not passed["executable-inquiry"] and metrics["inquiry_feasible"] == 0


def test_stopping_is_valid_but_not_information_optimal():
    value = archive_reference("frontier")
    value["inquiry"] = {"possible": list(story_set(tuple(range(53)), "frontier"))}
    passed, metrics = archive_assess(json.loads(json.dumps(value)), "frontier")
    assert passed["executable-inquiry"] and not passed["optimal-residual-ambiguity"]
    assert metrics["residual_stories"] == 6 and metrics["residual_regret"] == 4


def test_cached_witnesses_are_not_mutated_by_callers():
    before = archive_reference("frontier")
    changed = archive_reference("frontier")
    changed["inquiry"]["ask"].reverse()
    assert archive_reference("frontier") == before


def test_known_reply_and_unavailable_questions_rejected():
    for query in (["请愿", "罢工"], ["复工", "调停"], ["封港", "封港"]):
        tree = {"ask": query, "yes": {"possible": []}, "no": {"possible": []}}
        with pytest.raises(ValueError):
            execute_inquiry(tree, "frontier")
