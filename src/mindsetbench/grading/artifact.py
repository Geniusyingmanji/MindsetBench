"""Semantic grading for generated plans and countermodels, without executing code."""

from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation
from fractions import Fraction

from mindsetbench.models.case import CaseGoldView
from mindsetbench.models.run import GradeResult, PartGrade
from mindsetbench.verification import transfer_worlds
from mindsetbench.verification.allocation_worlds import allocation_assess
from mindsetbench.verification.archive_worlds import CRITERIA as ARCHIVE_CRITERIA
from mindsetbench.verification.archive_worlds import archive_assess
from mindsetbench.verification.depth_worlds import (
    LOCK_COSTS,
    NODES,
    cascade_oracle,
    cascade_score,
    causal_effect,
    causal_feasible,
    causal_oracle,
    lock_feasible,
    policy_expectations,
    policy_oracle,
)
from mindsetbench.verification.performative_worlds import CRITERIA as PERFORMATIVE_CRITERIA
from mindsetbench.verification.performative_worlds import assess as performative_assess

CRITERIA = {
    "transfer-plan": transfer_worlds.CRITERIA,
    "performative-policy": PERFORMATIVE_CRITERIA,
    "archive-inquiry": ARCHIVE_CRITERIA,
    "cascade-plan": ("legal-purchase", "optimal-worst-case", "optimal-scenario-total"),
    "conservation-policy": ("executable-all-branches", "optimal-policy-value"),
    "causal-witness": (
        "compatible-low-world",
        "compatible-high-world",
        "sharp-bounds",
        "attains-low",
        "attains-high",
        "minimax-randomization",
        "regret-certificate",
    ),
    "allocation-certificate": (
        "legal-policy",
        "compatible-adversary",
        "regret-upper-bound",
        "minimax-policy",
        "matching-lower-certificate",
    ),
}


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError(f"non-finite JSON constant {value}")


def parse_artifact(text: str):
    if len(text) > 65536:
        raise ValueError("artifact exceeds 65536 characters")
    value = json.loads(text, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    if not isinstance(value, dict):
        raise ValueError("artifact must be a JSON object")
    return value


def extract_artifact_answer(text: str, *, require_marker: bool = True):
    matches = list(re.finditer(r"^\s*ANSWER\s*[:：]", text, re.MULTILINE | re.IGNORECASE))
    if not matches and require_marker:
        return None, "missing-answer-marker"
    payload = (text[matches[-1].end() :] if matches else text).strip()
    if payload.startswith(("```json\n", "```\n")) and payload.endswith("```"):
        payload = payload.split("\n", 1)[1][:-3].strip()
    return (payload, None) if payload else (None, "empty-answer")


def _number(value) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError("expected finite number or fraction string")
    raw = str(value)
    if len(raw) > 128:
        raise ValueError("numeric certificate too long")
    if "/" not in raw:
        try:
            decimal = Decimal(raw)
        except InvalidOperation as exc:
            raise ValueError("invalid numeric certificate") from exc
        if not decimal.is_finite() or abs(decimal.as_tuple().exponent) > 100:
            raise ValueError("non-finite or excessive numeric exponent")
    parsed = Fraction(raw)
    # Also rejects JSON overflow parsed as infinity through Fraction().
    if abs(parsed) > 10000:
        raise ValueError("numeric certificate out of range")
    return parsed


def _near(left, right):
    return abs(left - right) <= Fraction(1, 10**6)


def assess_artifact(kind: str, variant: str, value: dict, *, case_id: str | None = None):
    if kind == "transfer-plan":
        if case_id not in transfer_worlds.IDS:
            raise ValueError("unknown transfer case")
        return transfer_worlds.assess(case_id, value)
    if kind == "performative-policy":
        return performative_assess(value, variant)
    if kind == "archive-inquiry":
        return archive_assess(value, variant)
    if kind == "allocation-certificate":
        return allocation_assess(value, variant, _number, _near)
    passed = {name: False for name in CRITERIA[kind]}
    metrics: dict[str, float] = {"feasible": 0.0}
    if kind == "cascade-plan":
        if set(value) != {"locks"} or not isinstance(value["locks"], list):
            raise ValueError("expected only locks: a list of institution IDs")
        items = value["locks"]
        if any(not isinstance(n, str) or n not in NODES for n in items) or len(set(items)) != len(
            items
        ):
            raise ValueError("unknown or duplicate institution")
        locked = frozenset(items)
        if not lock_feasible(locked, variant):
            return passed, metrics
        passed["legal-purchase"] = True
        actual, best = cascade_score(locked, variant), cascade_oracle(variant)[0]
        passed["optimal-worst-case"] = actual[0] == best[0]
        passed["optimal-scenario-total"] = actual == best
        metrics.update(
            feasible=1.0,
            worst=actual[0],
            total=actual[1],
            worst_regret=actual[0] - best[0],
            cost=len(locked) if variant == "base" else sum(LOCK_COSTS[n] for n in locked),
        )
    elif kind == "conservation-policy":
        if set(value) != {"policy"}:
            raise ValueError("expected only policy: a declarative tree")
        expectations = policy_expectations(value["policy"], variant)
        actual, best = min(expectations), policy_oracle(variant)[0]
        passed["executable-all-branches"] = True
        passed["optimal-policy-value"] = actual == best
        metrics.update(
            feasible=1.0,
            value=float(actual),
            oracle_value=float(best),
            value_regret=float(best - actual),
        )
        metrics.update({f"prior_{i}_value": float(v) for i, v in enumerate(expectations, 1)})
    else:
        fields = {"lower", "upper", "low_world", "high_world", "p", "regret"}
        if set(value) != fields:
            raise ValueError("missing or extra causal certificate fields")
        lower, upper, p, regret = (_number(value[n]) for n in ("lower", "upper", "p", "regret"))
        if not (0 <= p <= 1) or lower > upper or regret < 0:
            raise ValueError("invalid interval, probability or regret")
        lo, hi, _, _, best_p, best_regret = causal_oracle(variant)
        low_ok = causal_feasible(value["low_world"], variant)
        high_ok = causal_feasible(value["high_world"], variant)
        passed["compatible-low-world"], passed["compatible-high-world"] = low_ok, high_ok
        passed["sharp-bounds"] = _near(lower, lo) and _near(upper, hi)
        passed["attains-low"] = low_ok and _near(causal_effect(value["low_world"]), lo)
        passed["attains-high"] = high_ok and _near(causal_effect(value["high_world"]), hi)
        passed["minimax-randomization"] = _near(p, best_p)
        cost = Fraction(1, 10) if variant == "base" else Fraction(3, 40)
        actual_regret = max(
            max(Fraction(0), effect - cost) - p * (effect - cost) for effect in (lo, hi)
        )
        passed["regret-certificate"] = _near(regret, actual_regret)
        metrics.update(
            feasible=float(low_ok and high_ok),
            policy_regret=float(actual_regret),
            oracle_regret=float(best_regret),
            excess_regret=float(actual_regret - best_regret),
        )
    return passed, metrics


def grade_artifact(gold: CaseGoldView, extracted: str | None, error: str | None):
    assert gold.evaluation is not None
    spec = gold.evaluation
    criteria = CRITERIA[spec.kind]
    passed = {name: False for name in criteria}
    metrics = {"feasible": 0.0}
    copy_match = lure_match = False
    parsed = None
    if extracted is not None:
        try:
            parsed = parse_artifact(extracted)
        except (ValueError, RecursionError) as exc:
            error = f"invalid-json-artifact: {exc}"
        if parsed is not None:
            # Copy matching is structural JSON equality, independent of key/whitespace
            # order, and deliberately not a claim to detect every similar strategy.
            for name, answer in (("copy", gold.copy_probe_answer), ("lure", gold.lure_answer)):
                if answer is not None:
                    match = parsed == parse_artifact(answer.legacy_value())
                    if name == "copy":
                        copy_match = match
                    else:
                        lure_match = match
            try:
                passed, metrics = assess_artifact(spec.kind, spec.variant, parsed, case_id=gold.id)
            except (ValueError, TypeError, KeyError, ZeroDivisionError, RecursionError) as exc:
                error = f"invalid-artifact-contract: {exc}"
    parts = [
        PartGrade(
            index=i,
            correct=passed[name],
            predicted=None if parsed is None else name,
            expected=name,
            reason=None if passed[name] else (error or "criterion-failed"),
        )
        for i, name in enumerate(criteria)
    ]
    return GradeResult(
        correct=all(passed.values()),
        extracted=extracted,
        part_results=parts,
        normalized_parts=[] if parsed is None else [json.dumps(parsed, sort_keys=True)],
        expected_part_count=len(criteria),
        parsed_part_count=0 if parsed is None else len(criteria),
        parse_error=error,
        matched_copy_probe=copy_match,
        matched_lure_answer=lure_match,
        artifact_metrics=metrics,
    )
