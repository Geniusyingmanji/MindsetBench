from mindsetbench.grading import grade_response
from mindsetbench.grading.artifact import parse_artifact
from mindsetbench.models.evaluation import ArtifactEvaluation
from mindsetbench.verification.archive_worlds import archive_contract, archive_lure
from mindsetbench.verification.base import VerificationCheck, VerificationResult
from mindsetbench.verification.registry import register


def verify_archive_case(case):
    variant = {"DEPTH-ARCHIVE-L4-01": "base", "DEPTH-ARCHIVE-L4-02": "frontier"}[case.id]
    spec = ArtifactEvaluation(kind="archive-inquiry", variant=variant)
    checks = []

    def check(name, actual, expected):
        checks.append(
            VerificationCheck(
                name=name, passed=actual == expected, actual=str(actual), expected=str(expected)
            )
        )

    check("evaluator-bound-to-case", case.target.evaluation, spec)
    check("public-contract", case.target.problem, archive_contract(variant))
    check("depth-metadata", bool(case.difficulty and len(case.difficulty.depth_steps) >= 5), True)
    gold = case.gold_view().model_copy(update={"evaluation": spec})
    check(
        "reference-all-criteria",
        grade_response(gold, "ANSWER: " + case.target.answer.legacy_value()).correct,
        True,
    )
    if case.lure is None or case.lure.answer is None or case.copy_probe is None:
        check("negative-controls-present", False, True)
    else:
        import json

        expected_lure = json.loads(json.dumps(archive_lure(variant)))
        check(
            "lure-follows-its-single-certified-timeline",
            parse_artifact(case.lure.answer.legacy_value()),
            expected_lure,
        )
        check("copy-equals-solved-lure", case.lure.answer, case.copy_probe.answer)
        copied = grade_response(gold, "ANSWER: " + case.copy_probe.answer.legacy_value())
        check("copy-is-not-solution", copied.correct, False)
        check("copy-detected", copied.matched_copy_probe, True)
    return VerificationResult(case_id=case.id, checks=checks, verifier="depth_archive-v1")


for case_id in ("DEPTH-ARCHIVE-L4-01", "DEPTH-ARCHIVE-L4-02"):
    register(case_id)(verify_archive_case)
