import asyncio
import copy
import json
import subprocess
import sys
from fractions import Fraction
from functools import cache
from itertools import product

import pytest
from pydantic import ValidationError

from mindsetbench.data import (
    PROJECT_ROOT,
    audit_surface,
    load_cases,
    load_schema_cards,
    validate_dataset,
    validate_difficulty_design,
    validate_schema_cards,
)
from mindsetbench.grading import grade_response
from mindsetbench.metrics.transfer import summarize_transfer
from mindsetbench.models.case import DifficultySpec, Split
from mindsetbench.models.prompt import Condition
from mindsetbench.models.run import ModelResponse
from mindsetbench.prompting import build_prompt
from mindsetbench.runner import ExperimentConfig, ResultStore, run_experiment
from mindsetbench.verification import verify_case
from mindsetbench.verification.depth_worlds import (
    MARGINS,
    PAYOFFS,
    PRIORS,
    TESTS,
    cascade_final,
    cascade_oracle,
    causal_effect,
    causal_feasible,
    causal_oracle,
    group_worlds,
    groups_for,
    policy_expectations,
    policy_oracle,
)

MANIFEST = PROJECT_ROOT / "data/manifests/depth-frontier6.json"


@pytest.fixture(scope="module")
def cases():
    return {c.id: c for c in load_cases(MANIFEST)}


def grade(case, artifact):
    return grade_response(case.gold_view(), "ANSWER: " + json.dumps(artifact))


def test_complete_development_suite_and_all_controls(cases):
    assert len(cases) == 6
    assert {c.split for c in cases.values()} == {Split.DEV}
    assert validate_difficulty_design(list(cases.values()), require_metadata=True).ok
    assert not audit_surface(list(cases.values())).issues
    cards = load_schema_cards(PROJECT_ROOT / "data/manifests/depth-frontier-cards.json")
    assert validate_schema_cards(cards, list(cases.values()), require_complete_levels=False).ok
    for case in cases.values():
        result = verify_case(case)
        assert result.passed, result
        assert case.lure and case.lure.answer
        copied = grade_response(case.gold_view(), "ANSWER: " + case.lure.answer.legacy_value())
        assert copied.matched_copy_probe and not copied.correct


def test_construction_does_not_drift():
    subprocess.run(
        [sys.executable, "scripts/build_depth_frontier.py", "--check"],
        cwd=PROJECT_ROOT,
        check=True,
        capture_output=True,
    )


def test_difficulty_intent_is_not_calibration(cases):
    case = next(iter(cases.values())).model_copy(deep=True)
    assert case.difficulty.calibrated_band is None
    case.split = Split.TEST
    assert "difficulty-uncalibrated-test" in {x.code for x in validate_dataset([case]).errors}
    with pytest.raises(ValidationError, match="calibrated_band"):
        DifficultySpec.model_validate({**case.difficulty.model_dump(), "calibrated_band": "D4"})
    view = case.prompt_view().model_dump()
    assert not {"difficulty", "evaluation", "target_answer", "calibrated_band"} & view.keys()


def test_json_prompt_does_not_inherit_semicolon_contract(cases):
    for case in cases.values():
        for condition in (
            Condition.TARGET_ONLY,
            Condition.WITH_SOURCE,
            Condition.WITH_LURE,
            Condition.WITH_BOTH,
        ):
            prompt = build_prompt(case.prompt_view(), condition)
            assert "多段答案使用分号分隔" not in prompt.user
            assert "ANSWER:" in prompt.user and "JSON 对象" in prompt.user
            assert case.target.answer.legacy_value() not in prompt.user


def test_plan_order_is_not_a_scoring_requirement(cases):
    assert grade(cases["DEPTH-CASCADE-L3-01"], {"locks": ["C", "B"]}).correct
    alternative = {"locks": ["G", "A", "E", "D"]}
    assert grade(cases["DEPTH-CASCADE-L3-02"], alternative).correct


def test_pretty_printed_and_fenced_json_do_not_create_false_errors(cases):
    gold = cases["DEPTH-CASCADE-L3-01"].gold_view()
    for text in (
        'ANSWER:\n{\n"locks": ["C", "B"]\n}',
        'ANSWER: ```json\n{"locks": ["B", "C"]}\n```',
    ):
        assert grade_response(gold, text).correct


def test_exogenous_shock_overrides_lock_and_multiple_worlds_matter():
    assert "A" in cascade_final(frozenset("A"), frozenset("AF"), None)
    assert cascade_oracle("base")[0] == (5, 12)
    assert cascade_oracle("frontier")[0] == (5, 42)


@pytest.mark.parametrize(
    "artifact",
    [
        {"locks": ["B", "B"]},
        {"locks": ["B", "C", "D"]},
        {"locks": ["X"]},
        {"locks": [["B"]]},
        {"locks": [True]},
        {"locks": ["B", "C"], "override_score": 1},
    ],
)
def test_invalid_purchase_never_earns_optimality(cases, artifact):
    result = grade(cases["DEPTH-CASCADE-L3-01"], artifact)
    assert not result.correct
    assert not any(p.correct for p in result.part_results)


@pytest.mark.parametrize(
    "raw",
    [
        '{"locks":["B"],"locks":["B","C"]}',
        '{"locks":NaN}',
        "[]",
        '{"locks":["B","C"]',
        '{"locks":' + "[" * 1200 + "0" + "]" * 1200 + "}",
    ],
)
def test_malformed_json_is_recorded_not_raised(cases, raw):
    result = grade_response(cases["DEPTH-CASCADE-L3-01"].gold_view(), "ANSWER: " + raw)
    assert not result.correct and result.parse_error


def test_missing_and_destroyed_query_branches_are_rejected(cases):
    case = cases["DEPTH-POLICY-L3-02"]
    artifact = json.loads(case.target.answer.legacy_value())
    missing = copy.deepcopy(artifact)
    del missing["policy"]["branches"]["RAG"]
    assert not grade(case, missing).correct
    invalid = {
        "policy": {
            "query": "SPECTRAL",
            "branches": {"RED": {"query": "FIBER", "branches": {}}, "BLUE": {"treat": "Z"}},
        }
    }
    result = grade(case, invalid)
    assert not result.correct and "destroyed" in result.parse_error


def test_feasible_but_suboptimal_policy_has_measurable_regret(cases):
    case = cases["DEPTH-POLICY-L3-01"]
    result = grade(case, {"policy": {"treat": "W"}})
    assert result.part_results[0].correct and not result.correct
    assert result.artifact_metrics["value_regret"] == 19.5


def test_policy_frontier_against_unpruned_subtree_enumeration():
    # Independent enumeration of every remaining policy's eight-state payoff
    # vector in the nontrivial PULP branch. No expected-value/Pareto pruning.
    @cache
    def brute(states, remaining, available):
        vectors = {
            tuple(remaining * row[s] if s in states else 0 for s in range(8))
            for row in PAYOFFS.values()
        }
        for query in available:
            cost, _, destroyed = TESTS[query]
            if cost > remaining:
                continue
            next_available = tuple(q for q in available if q != query and q not in destroyed)
            children = [
                brute(g, remaining - cost, next_available)
                for g in groups_for(states, query).values()
            ]
            for combination in product(*children):
                vectors.add(tuple(sum(items) for items in zip(*combination, strict=True)))
        return frozenset(vectors)

    pulp = brute((4, 5, 6, 7), 9, ("SPECTRAL", "WATERMARK", "XRF"))
    # W pointwise dominates all alternatives in RAG and more tests waste volumes.
    rag = tuple(9 * PAYOFFS["W"][s] if s < 4 else 0 for s in range(8))

    def objective(vector):
        total = tuple(a + b for a, b in zip(rag, vector, strict=True))
        return min(
            Fraction(sum(a * b for a, b in zip(total, p, strict=True)), sum(p)) for p in PRIORS
        )

    assert max(map(objective, pulp)) == policy_oracle("frontier")[0] == Fraction(8845, 83)
    assert policy_oracle("base")[0] == Fraction(107)
    # Treating ambiguity as a 50/50 mixture favours this different policy.
    mixture = {"query": "FIBER", "branches": {"RAG": {"treat": "W"}, "PULP": {"treat": "Y"}}}
    assert min(policy_expectations(mixture, "frontier")) < policy_oracle("frontier")[0] - 2


def test_alternative_causal_witness_gets_full_credit(cases):
    case = cases["DEPTH-MODELING-L4-02"]
    artifact = json.loads(case.target.answer.legacy_value())
    # Preserve all observed margins, no harm in group 1 and eight helped overall,
    # but reallocate helped people across the two groups and observed arms.
    alternative = [[[6, 1, 0, 3], [3, 6, 0, 1]], [[4, 0, 0, 6], [6, 1, 0, 3]]]
    assert causal_feasible(alternative, "frontier")
    assert causal_effect(alternative) == Fraction(1, 5)
    artifact["high_world"] = alternative
    artifact["p"], artifact["regret"] = 5 / 12, 7 / 96
    assert grade(case, artifact).correct


def test_causal_constraints_and_policy_are_independently_scored(cases):
    case = cases["DEPTH-MODELING-L4-02"]
    artifact = json.loads(case.target.answer.legacy_value())
    artifact["low_world"][0][0][0] += 1
    result = grade(case, artifact)
    assert not result.correct
    assert not result.part_results[0].correct and result.part_results[5].correct
    artifact = json.loads(case.target.answer.legacy_value())
    artifact["p"] = 1
    result = grade(case, artifact)
    assert not result.correct and result.artifact_metrics["excess_regret"] > 0.1


def test_causal_bounds_from_full_base_enumeration():
    effects = [causal_effect((world,)) for world in group_worlds(MARGINS["base"][0])]
    assert min(effects) == causal_oracle("base")[0] == Fraction(-3, 10)
    assert max(effects) == causal_oracle("base")[1] == Fraction(7, 10)


def test_verifier_rejects_changed_facts_and_wrong_gold(cases):
    case = cases["DEPTH-CASCADE-L3-01"].model_copy(deep=True)
    case.target.problem = case.target.problem.replace("最多买两家", "最多买三家")
    assert not verify_case(case).passed
    case = cases["DEPTH-POLICY-L3-01"].model_copy(deep=True)
    case.target.answer = case.lure.answer
    assert not verify_case(case).passed


def test_artifact_runner_sqlite_and_report_roundtrip(cases, tmp_path):
    case = cases["DEPTH-POLICY-L3-01"]

    class WitnessProvider:
        async def generate(self, request):
            return ModelResponse(
                text="ANSWER: " + case.target.answer.legacy_value(),
                model=request.model,
                finish_reason="stop",
            )

    config = ExperimentConfig(
        experiment_id="depth-test", model="fixture", conditions=[Condition.TARGET_ONLY]
    )
    with ResultStore(tmp_path / "test.sqlite") as store:
        records = asyncio.run(run_experiment([case], config, WitnessProvider(), store))
        assert len(records) == 1 and records[0].grade.correct
        restored = store.load_trials("depth-test")
        assert restored[0].intended_difficulty_band == "D3"
        assert restored[0].calibrated_difficulty_band is None
        report = summarize_transfer(restored)
        assert (
            report["artifact_metrics_by_case"][case.id]["target-only"]["value_regret"]["mean"] == 0
        )
        assert asyncio.run(run_experiment([case], config, WitnessProvider(), store)) == []
