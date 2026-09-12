"""Bind each allocation case to its exact public world and semantic evaluator."""

from fractions import Fraction

from mindsetbench.grading import grade_response
from mindsetbench.grading.artifact import parse_artifact
from mindsetbench.models.evaluation import ArtifactEvaluation
from mindsetbench.verification.allocation_worlds import action_values, allocation_contract
from mindsetbench.verification.base import VerificationCheck, VerificationResult
from mindsetbench.verification.registry import register


def verify_allocation_case(case):
    variant = {"DEPTH-ALLOCATION-L4-01": "base", "DEPTH-ALLOCATION-L4-02": "frontier"}[case.id]
    spec = ArtifactEvaluation(kind="allocation-certificate", variant=variant)
    checks = []

    def check(name, actual, expected):
        checks.append(
            VerificationCheck(
                name=name, passed=actual == expected, actual=str(actual), expected=str(expected)
            )
        )

    check("evaluator-bound-to-case", case.target.evaluation, spec)
    check("public-world-contract", case.target.problem, allocation_contract(variant))
    check(
        "difficulty-metadata-present",
        bool(case.difficulty and len(case.difficulty.depth_steps) >= 5),
        True,
    )
    gold = case.gold_view().model_copy(update={"evaluation": spec})
    check(
        "reference-primal-dual-valid",
        grade_response(gold, "ANSWER: " + case.target.answer.legacy_value()).correct,
        True,
    )
    if case.lure is None or case.lure.answer is None or case.copy_probe is None:
        check("controls-present", False, True)
    else:
        check("solved-lure-matches-copy", case.lure.answer, case.copy_probe.answer)
        copied = grade_response(gold, "ANSWER: " + case.lure.answer.legacy_value())
        check("copy-not-optimal", copied.correct, False)
        check("copy-detected", copied.matched_copy_probe, True)
        lure = parse_artifact(case.lure.answer.legacy_value())
        check(
            "fully-known-pilot-utilities",
            action_values(lure["adversary"][0]["world"], "base"),
            (Fraction(0), Fraction(3, 20), Fraction(-1, 20)),
        )
        check("lure-optimal-pure-action", lure["policy"], {"NONE": 0, "NORTH": 1, "SOUTH": 0})
        check("lure-regret", lure["regret"], 0)
    return VerificationResult(case_id=case.id, checks=checks, verifier="depth_allocation-v1")


for case_id in ("DEPTH-ALLOCATION-L4-01", "DEPTH-ALLOCATION-L4-02"):
    register(case_id)(verify_allocation_case)
