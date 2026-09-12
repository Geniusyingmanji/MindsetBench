"""Audit construction contracts and witness correctness for depth-frontier cases."""

from mindsetbench.grading import grade_response
from mindsetbench.grading.artifact import parse_artifact
from mindsetbench.models.evaluation import ArtifactEvaluation
from mindsetbench.verification.base import VerificationCheck, VerificationResult
from mindsetbench.verification.depth_worlds import CONTRACTS, PAYOFFS, policy_expectations
from mindsetbench.verification.registry import register

KINDS = {
    "CASCADE": ("cascade-plan", 3),
    "POLICY": ("conservation-policy", 3),
    "MODELING": ("causal-witness", 4),
}
EXPECTED = {
    f"DEPTH-{code}-L{level}-0{i}": ArtifactEvaluation(kind=kind, variant=variant)
    for code, (kind, level) in KINDS.items()
    for i, variant in enumerate(("base", "frontier"), 1)
}


def verify_depth_case(case):
    spec = EXPECTED[case.id]
    checks = []

    def check(name, actual, expected):
        checks.append(
            VerificationCheck(
                name=name, passed=actual == expected, actual=str(actual), expected=str(expected)
            )
        )

    check("evaluator-bound-to-case", case.target.evaluation, spec)
    check("public-world-contract", case.target.problem, CONTRACTS[spec.kind](spec.variant))
    check("difficulty-metadata-present", case.difficulty is not None, True)
    check(
        "depth-steps-explicit",
        bool(case.difficulty and len(case.difficulty.depth_steps) >= 4),
        True,
    )
    # Pin the evaluator independently of possibly tampered metadata in the dataset.
    gold = case.gold_view().model_copy(update={"evaluation": spec})
    correct = grade_response(gold, "ANSWER: " + case.target.answer.legacy_value())
    check("reference-artifact-valid-and-optimal", correct.correct, True)
    if case.lure is None or case.lure.answer is None or case.copy_probe is None:
        check("negative-controls-present", False, True)
    else:
        check("copy-matches-solved-lure", case.copy_probe.answer, case.lure.answer)
        copied = grade_response(gold, "ANSWER: " + case.copy_probe.answer.legacy_value())
        check("copy-is-not-a-target-solution", copied.correct, False)
        check("copy-is-detected", copied.matched_copy_probe, True)
        lure = parse_artifact(case.lure.answer.legacy_value())
        if spec.kind == "conservation-policy":
            actual = min(policy_expectations(lure["policy"], spec.variant))
            best = max(min(policy_expectations({"treat": a}, spec.variant)) for a in PAYOFFS)
            check("lure-optimal-when-testing-forbidden", actual, best)
        elif spec.kind == "cascade-plan":
            check(
                "lure-obeys-its-mandated-list",
                lure["locks"],
                ["C", "I"] if spec.variant == "base" else ["C", "I", "A"],
            )
        else:
            from fractions import Fraction

            from mindsetbench.verification.depth_worlds import causal_effect

            check("fully-measured-lure-effect", causal_effect(lure["low_world"]), Fraction(7, 10))
            check("lure-identified-world", lure["low_world"], lure["high_world"])
            check("lure-positive-net-benefit", lure["p"], 1)
            check("lure-knows-world-regret", lure["regret"], 0)
    return VerificationResult(case_id=case.id, checks=checks, verifier="depth_frontier-v1")


for case_id in EXPECTED:
    register(case_id)(verify_depth_case)
