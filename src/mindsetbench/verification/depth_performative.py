import json

from mindsetbench.grading import grade_response
from mindsetbench.grading.artifact import parse_artifact
from mindsetbench.models.evaluation import ArtifactEvaluation
from mindsetbench.verification.base import VerificationCheck, VerificationResult
from mindsetbench.verification.performative_worlds import contract
from mindsetbench.verification.registry import register


def verify_performative_case(case):
    variant = {"DEPTH-PERFORMATIVE-L4-01": "base", "DEPTH-PERFORMATIVE-L4-02": "frontier"}[case.id]
    checks = []

    def check(name, actual, expected):
        checks.append(
            VerificationCheck(
                name=name, passed=actual == expected, actual=str(actual), expected=str(expected)
            )
        )

    spec = ArtifactEvaluation(kind="performative-policy", variant=variant)
    check("evaluator-bound-to-case", case.target.evaluation, spec)
    check("public-contract", case.target.problem, contract(variant))
    gold = case.gold_view().model_copy(update={"evaluation": spec})
    check(
        "reference-all-criteria",
        grade_response(gold, "ANSWER: " + case.target.answer.legacy_value()).correct,
        True,
    )
    check("negative-controls-present", bool(case.copy_probe and case.lure), True)
    if case.copy_probe and case.lure:
        check("copy-equals-lure", case.copy_probe.answer, case.lure.answer)
        copied = grade_response(gold, "ANSWER: " + case.copy_probe.answer.legacy_value())
        check("copy-fails", copied.correct, False)
        check("copy-detected", copied.matched_copy_probe, True)
        check(
            "lure-zero-cost",
            parse_artifact(case.lure.answer.legacy_value()),
            json.loads(
                '{"countermodels": [], "model_count": 1, "policy": {"fund": []}, "worst_cost": 0}'
            ),
        )
    return VerificationResult(case_id=case.id, checks=checks, verifier="depth_performative-v1")


for case_id in ("DEPTH-PERFORMATIVE-L4-01", "DEPTH-PERFORMATIVE-L4-02"):
    register(case_id)(verify_performative_case)
