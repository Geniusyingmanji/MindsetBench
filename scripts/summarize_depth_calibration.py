"""Export read-only, auditable depth results to stdout; never turn missing trials into errors.

Use apply_patch to save the emitted JSON as a reviewable repository report.
Generation caps, malformed artifacts and actual semantic failures are separate.
"""

import argparse
import hashlib
import json
import sqlite3
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path


def summarize(database, experiment_id, *, regrade_dataset=None, regrade_note=None):
    if (regrade_dataset is None) != (regrade_note is None):
        raise ValueError("regrading requires both a frozen dataset and an explicit revision note")
    if regrade_note is not None and not regrade_note.strip():
        raise ValueError("regrade note cannot be empty")
    regrade = None
    with sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True) as connection:
        config_row = connection.execute(
            "SELECT config_json FROM experiments WHERE experiment_id=?", (experiment_id,)
        ).fetchone()
        if config_row is None:
            raise ValueError("unknown experiment")
        config = json.loads(config_row[0])
        records = [
            json.loads(r[0])
            for r in connection.execute(
                "SELECT record_json FROM trials WHERE experiment_id=? "
                "ORDER BY case_id,condition,sample_index",
                (experiment_id,),
            )
        ]
        if regrade_dataset is not None:
            regrade = regrade_records(
                connection, experiment_id, records, regrade_dataset, regrade_note
            )
    grouped = defaultdict(list)
    for record in records:
        grouped[(record["case_id"], record["condition"])].append(record)
    groups = []
    for (case_id, condition), rows in sorted(grouped.items()):
        metrics = defaultdict(list)
        failures = Counter()
        for row in rows:
            grade = row["grade"]
            category = failure_class(row)
            if category != "correct":
                failures[category] += 1
            for key, value in grade.get("artifact_metrics", {}).items():
                metrics[key].append(value)
        groups.append(
            {
                "case_id": case_id,
                "condition": condition,
                "scored": len(rows),
                "planned": config["samples_per_item"],
                "correct": sum(r["grade"]["correct"] for r in rows),
                "copy_probe_matches": sum(bool(r["grade"].get("matched_copy_probe")) for r in rows),
                "lure_answer_matches": sum(
                    bool(r["grade"].get("matched_lure_answer")) for r in rows
                ),
                "failure_categories": dict(failures),
                "criteria": dict(
                    Counter(
                        p["expected"]
                        for r in rows
                        for p in r["grade"]["part_results"]
                        if p["correct"]
                    )
                ),
                "metrics": {
                    k: {"mean": sum(v) / len(v), "scored": len(v)} for k, v in metrics.items()
                },
            }
        )
    return {
        "snapshot_utc": datetime.now(UTC).isoformat(),
        "experiment_id": experiment_id,
        "config": config,
        "saved_trials": len(records),
        "returned_models": dict(Counter(r["response"]["model"] for r in records)),
        "parameter_adaptations": sorted(
            {
                a
                for r in records
                for a in r["response"].get("raw_metadata", {}).get("negotiated_parameters", [])
            }
        ),
        "groups": groups,
        **({"regrade": regrade} if regrade is not None else {}),
        "trials": [
            {
                "case_id": r["case_id"],
                "condition": r["condition"],
                "sample_index": r["sample_index"],
                "prompt_sha256": r["prompt"]["prompt_sha256"],
                "correct": r["grade"]["correct"],
                "matched_copy_probe": bool(r["grade"].get("matched_copy_probe")),
                "matched_lure_answer": bool(r["grade"].get("matched_lure_answer")),
                "failure_category": failure_class(r),
                "finish_reason": r["response"].get("finish_reason"),
                "output_tokens": r["response"].get("output_tokens"),
                "parse_error": r["grade"].get("parse_error"),
                "artifact_metrics": r["grade"].get("artifact_metrics", {}),
                "answer": r["grade"].get("extracted"),
                **(
                    {
                        # The shared extracted answer is already recorded above;
                        # omit duplicate answer encodings, retain every score field.
                        "stored_grade": score_fields(r["stored_grade"]),
                        "regraded_grade": score_fields(r["grade"]),
                    }
                    if "stored_grade" in r
                    else {}
                ),
            }
            for r in records
        ],
        "interpretation": (
            "Development snapshot, not a held-out test. "
            "Missing trials are unobserved, not wrong. "
            "A length finish denotes a token-budget limitation, not by itself reasoning failure. "
            "The requested temperature may be dropped by the provider; "
            "inspect parameter_adaptations. Token usage can include invisible reasoning. "
            "Compare source effects only with equal budgets "
            "and completed, paired samples; do not selectively rerun only failures."
        ),
    }


def score_fields(grade):
    return {k: v for k, v in grade.items() if k not in {"extracted", "normalized_parts"}}


def regrade_records(connection, experiment_id, records, dataset, note):
    """Regrade an in-memory copy, after checking frozen cases AND exact prompts.

    This deliberately never updates SQLite. Random/context-dependent conditions
    need their own replay context and are refused rather than guessed.
    """
    from mindsetbench.data import load_cases
    from mindsetbench.grading import grade_response
    from mindsetbench.models.prompt import Condition
    from mindsetbench.prompting import build_prompt

    cases = load_cases(dataset)
    payload = json.dumps(
        [c.model_dump(mode="json") for c in cases],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode()).hexdigest()
    try:
        snapshot = connection.execute(
            "SELECT sha256, cases_json FROM dataset_snapshots WHERE experiment_id=?",
            (experiment_id,),
        ).fetchone()
    except sqlite3.OperationalError as exc:
        raise ValueError("regrading requires a preregistered dataset snapshot") from exc
    if snapshot is None or snapshot[0] != digest or snapshot[1] != payload:
        raise ValueError("regrade dataset does not match the immutable experiment snapshot")
    by_id = {c.id: c for c in cases}
    if len(by_id) != len(cases):
        raise ValueError("duplicate case IDs in regrade dataset")
    allowed = {
        Condition.TARGET_ONLY,
        Condition.WITH_SOURCE,
        Condition.WITH_LURE,
        Condition.WITH_BOTH,
        # H3 hints are fully contained in the frozen case. External libraries,
        # random references and trajectory prefixes still require replay context.
        Condition.H3_ORACLE_MINDSET,
        Condition.H3_FALSE_MINDSET,
    }
    changed = []
    for record in records:
        condition = Condition(record["condition"])
        if condition not in allowed:
            raise ValueError("regrading this condition requires an explicit replay context")
        case = by_id.get(record["case_id"])
        if case is None:
            raise ValueError("saved trial has no matching frozen case")
        expected = build_prompt(case.prompt_view(), condition).model_dump(mode="json")
        if any(
            record["prompt"][k] != expected[k]
            for k in ("case_id", "condition", "system", "user", "template_version", "prompt_sha256")
        ):
            raise ValueError("saved prompt does not match the frozen case and current template")
        original = record["grade"]
        corrected = grade_response(case.gold_view(), record["response"]["text"]).model_dump(
            mode="json"
        )
        record["stored_grade"], record["grade"] = original, corrected
        if corrected != original:
            changed.append(
                {
                    "case_id": record["case_id"],
                    "condition": record["condition"],
                    "sample_index": record["sample_index"],
                    "stored_correct": original["correct"],
                    "regraded_correct": corrected["correct"],
                    "stored_parse_error": original.get("parse_error"),
                    "regraded_parse_error": corrected.get("parse_error"),
                }
            )
    return {
        "revision_note": note,
        "dataset": str(dataset),
        "dataset_sha256": digest,
        "full_frozen_dataset_verified": True,
        "exact_prompts_verified": True,
        "all_saved_trials_regraded": len(records),
        "original_database_modified": False,
        "changed_trials": changed,
    }


def failure_class(record):
    if record["grade"]["correct"]:
        return "correct"
    if record["response"].get("finish_reason") == "length":
        return "budget-truncation"
    if record["grade"].get("parse_error"):
        return "format-or-contract"
    return "semantic-failure"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    parser.add_argument("--experiment-id", required=True)
    parser.add_argument("--regrade-dataset")
    parser.add_argument("--regrade-note")
    args = parser.parse_args()
    print(
        json.dumps(
            summarize(
                args.database,
                args.experiment_id,
                regrade_dataset=args.regrade_dataset,
                regrade_note=args.regrade_note,
            ),
            ensure_ascii=False,
            indent=2,
        )
    )
