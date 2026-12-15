import json

from mindsetbench.verification.base import VerificationCheck, VerificationResult
from mindsetbench.verification.registry import register
from mindsetbench.verification.transfer_worlds import IDS, assess, solve, worlds


def verify(case):
    w = worlds()[case.id]
    gold = json.loads(case.target.answer.legacy_value())
    lure = json.loads(case.lure.answer.legacy_value())
    facts = {
        "reference": gold == solve(w),
        "public-contract": case.target.problem == w["problem"],
        "reference-replay": all(assess(case.id, gold)[0].values()),
        "negative-control": not all(assess(case.id, lure)[0].values()),
        "probe": case.copy_probe.answer == case.lure.answer,
    }
    return VerificationResult(
        case_id=case.id,
        verifier="transfer100",
        checks=[
            VerificationCheck(name=k, actual=str(v), expected="True", passed=v)
            for k, v in facts.items()
        ],
    )


for id_ in IDS:
    register(id_)(verify)
