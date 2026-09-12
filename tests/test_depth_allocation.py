import copy
import importlib.util
import json
import subprocess
import sys
from fractions import Fraction as F
from itertools import product
from types import SimpleNamespace

import pytest

from mindsetbench.data import PROJECT_ROOT, load_cases, validate_dataset
from mindsetbench.grading import grade_response
from mindsetbench.grading.artifact import _near, _number
from mindsetbench.models.prompt import Condition
from mindsetbench.prompting import build_prompt
from mindsetbench.verification import verify_case
from mindsetbench.verification.allocation_worlds import (
    action_values,
    allocation_assess,
    allocation_oracle,
    allocation_reference,
    joint_worlds,
    loss_vector,
    solve_unique,
)
from mindsetbench.verification.depth_worlds import causal_feasible


@pytest.fixture(scope="module")
def cases():
    return load_cases(PROJECT_ROOT / "data/manifests/depth-allocation2.json")


@pytest.mark.parametrize("variant", ["base", "frontier"])
def test_exact_primal_dual_and_all_worlds(variant):
    value, policy, certificate = allocation_oracle(variant)
    assert value == (F(1, 7) if variant == "base" else F(783, 4250))
    assert len(joint_worlds()) == 117
    assert all(causal_feasible(w, "frontier") for w in joint_worlds())
    assert sum(policy) == 1 and min(policy) >= 0
    assert (
        max(
            sum(p * x for p, x in zip(policy, loss_vector(w, variant), strict=True))
            for w in joint_worlds()
        )
        == value
    )
    for i in range(3):
        assert (
            sum(F(e["weight"]) * loss_vector(e["world"], variant)[i] for e in certificate) >= value
        )


def test_independent_endpoint_game_certificate():
    # Direct arithmetic from two explicit populations, without LP/Pareto helpers.
    first = (((7, 0, 0, 3), (3, 0, 0, 7)), ((0, 4, 0, 6), (6, 4, 0, 0)))
    second = (((6, 1, 0, 3), (3, 7, 0, 0)), ((4, 0, 6, 0), (0, 0, 6, 4)))
    assert action_values(first, "base") == (0, F(-1, 20), F(3, 20))
    assert action_values(second, "base") == (0, F(3, 20), F(-7, 20))
    # Losses of NORTH/SOUTH in these worlds are (1/5,0) and (0,1/2).
    # q=5/7 balances them; adversary weights 5/7 and 2/7 bound every action.
    assert F(5, 7) * F(1, 5) == F(2, 7) * F(1, 2) == F(1, 7)
    assert F(3, 20) > F(1, 7)  # NONE cannot beat the same certificate.


def test_mutating_reference_does_not_poison_cached_oracle():
    original = allocation_reference("base")
    changed = allocation_reference("base")
    changed["adversary"][0]["weight"] = "0"
    assert allocation_reference("base") == original


def test_all_feasible_effects_independently_enumerated():
    effects = set()
    # North harm=0. Its missing Y1 among seven control failures, plus unknown
    # untreated Y0 among seven treated successes, determine its helper count.
    for cn, tn, cs, bs, ts, ds in product(
        range(8), range(8), range(5), range(7), range(7), range(5)
    ):
        if cn + tn + cs + ds != 8:
            continue
        effects.add((cn + tn, cs + ds - (6 - bs) - ts))
    actual = {tuple(sum(r[1] - r[2] for r in g) for g in w) for w in joint_worlds()}
    assert actual == effects


def test_case_contracts_and_blinded_prompts(cases):
    assert validate_dataset(cases, strict_v1=True).ok
    for case in cases:
        assert verify_case(case).passed
        for condition in (Condition.TARGET_ONLY, Condition.WITH_SOURCE, Condition.WITH_BOTH):
            prompt = build_prompt(case.prompt_view(), condition)
            assert case.target.answer.legacy_value() not in prompt.user
        assert grade_response(
            case.gold_view(), "ANSWER: " + case.target.answer.legacy_value()
        ).correct
        copied = grade_response(
            case.gold_view(), "ANSWER: " + case.copy_probe.answer.legacy_value()
        )
        assert copied.matched_copy_probe and not copied.correct


def test_construction_sync():
    subprocess.run(
        [sys.executable, "scripts/build_depth_allocation.py", "--check"],
        cwd=PROJECT_ROOT,
        check=True,
        capture_output=True,
    )


def test_alternative_dual_witness_and_order(cases):
    value = allocation_reference("base")
    value["adversary"].reverse()
    # Redistribute north's eight helpers across observed arms, keeping all margins.
    value["adversary"][0]["world"] = [
        [[5, 2, 0, 3], [3, 6, 0, 1]],
        [[4, 0, 6, 0], [0, 0, 6, 4]],
    ]
    result = grade_response(cases[0].gold_view(), "ANSWER: " + json.dumps(value))
    assert result.correct


@pytest.mark.parametrize(
    "mutate",
    [
        lambda v: v["policy"].update(NONE=-1),
        lambda v: v["policy"].update(NORTH=True),
        lambda v: v.update(regret="1e9999999"),
        lambda v: v["adversary"][0].update(weight=-1),
        lambda v: v.update(adversary=[]),
        lambda v: v["adversary"][0].update(world=[[[0, 0, 0, 0]]]),
        lambda v: v.update(extra="override"),
    ],
)
def test_invalid_certificates_rejected(cases, mutate):
    value = copy.deepcopy(allocation_reference("base"))
    mutate(value)
    assert not grade_response(cases[0].gold_view(), "ANSWER: " + json.dumps(value)).correct


def test_partial_policy_success_does_not_hide_bad_proof():
    value = allocation_reference("base")
    value["adversary"] = value["adversary"][:1]
    value["adversary"][0]["weight"] = 1
    passed, metrics = allocation_assess(value, "base", _number, _near)
    assert passed["minimax-policy"] and not passed["matching-lower-certificate"]
    assert metrics["duality_gap"] > 0


def test_nonexistent_pasted_world_and_transport_matter():
    value = allocation_reference("base")
    bad = copy.deepcopy(value)
    # Each region alone fits its observations, but combining both best helper
    # populations violates the shared exactly-eight audit.
    bad["adversary"][0]["world"] = [
        value["adversary"][1]["world"][0],
        value["adversary"][0]["world"][1],
    ]
    passed, _ = allocation_assess(bad, "base", _number, _near)
    assert not passed["compatible-adversary"]
    passed, metrics = allocation_assess(value, "frontier", _number, _near)
    assert not passed["minimax-policy"] and metrics["excess_regret"] > 0


def test_rectangular_solver_and_degenerate_pure_policy(monkeypatch):
    assert solve_unique([[1, 0], [0, 1], [1, 1]], [2, 3, 5], 2) == (2, 3)
    assert solve_unique([[1, 0], [0, 1], [1, 1]], [2, 3, 6], 2) is None
    assert solve_unique([[1, 1]], [2], 2) is None
    import mindsetbench.verification.allocation_worlds as module

    original = module.action_values
    monkeypatch.setattr(
        module,
        "action_values",
        lambda w, v: (F(0), original(w, v)[1] - F(1, 100), original(w, v)[2] - F(1, 100)),
    )
    allocation_oracle.cache_clear()
    try:
        value, policy, certificate = allocation_oracle("base")
        assert value == F(7, 50) and policy == (1, 0, 0)
        assert len(certificate) == 2
    finally:
        allocation_oracle.cache_clear()


def load_guard():
    spec = importlib.util.spec_from_file_location(
        "depth_guard", PROJECT_ROOT / "scripts/run_depth_calibration.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_immutable_experiment_snapshot(tmp_path, cases):
    guard = load_guard()
    db = tmp_path / "run.sqlite"
    digest = guard.snapshot_dataset(db, "test", cases)
    assert guard.snapshot_dataset(db, "test", cases) == digest
    changed = copy.deepcopy(cases)
    changed[0].target.problem += "changed"
    with pytest.raises(ValueError, match="dataset changed"):
        guard.snapshot_dataset(db, "test", changed)


def test_credential_fallback_is_scoped_and_never_logged(monkeypatch, capsys):
    guard = load_guard()
    monkeypatch.delenv("TEST_DEPTH_KEY", raising=False)
    monkeypatch.setattr(guard.sys, "platform", "darwin")
    calls = []

    def fake_run(*args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout="synthetic-secret\n")

    monkeypatch.setattr(guard.subprocess, "run", fake_run)
    with pytest.raises(ValueError, match="Matrix-only"):
        guard.get_credential("TEST_DEPTH_KEY", "https://other.example/v1")
    assert not calls
    assert guard.get_credential("TEST_DEPTH_KEY", guard.ENDPOINT) == "synthetic-secret"
    assert "synthetic-secret" not in capsys.readouterr().out
    monkeypatch.setenv("TEST_DEPTH_KEY", "env-secret")
    assert guard.get_credential("TEST_DEPTH_KEY", guard.ENDPOINT) == "env-secret"
    assert len(calls) == 1
