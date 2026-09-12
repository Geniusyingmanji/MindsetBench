"""Read-only pooling of frozen open-task cohorts; collection counts, never scores."""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from mindsetbench.open_runner import OpenRunConfig, export_open
from mindsetbench.open_tasks import SYSTEM, TEMPLATE, OpenSuite, digest


def summarize_replication(
    cohorts: Sequence[tuple[str | Path, str]], *, allow_partial: bool = False
) -> dict:
    if len(cohorts) < 2:
        raise ValueError("at least two distinct cohorts are required")
    ids = [experiment_id for _, experiment_id in cohorts]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate experiment IDs would double-count a cohort")
    signature = None
    groups = {}
    summaries = []
    text_index = defaultdict(list)
    seed_index = defaultdict(list)
    returned_models = set()
    for database, experiment_id in cohorts:
        report = export_open(database, experiment_id)
        complete = report["completed_episodes"] == report["planned_episodes"]
        if not allow_partial and not complete:
            raise ValueError("incomplete cohort; allow_partial is required")
        with sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True) as conn:
            row = conn.execute(
                "SELECT snapshot_json FROM open_experiments WHERE id=?", (experiment_id,)
            ).fetchone()
        if row is None:
            raise ValueError("experiment disappeared while reading")
        snapshot = json.loads(row[0])
        suite = OpenSuite.model_validate(snapshot["suite"])
        config = OpenRunConfig.model_validate(snapshot["config"])
        if digest(suite) != report["suite_sha256"]:
            raise ValueError("suite changed while reading")
        if snapshot.get("system") != SYSTEM or snapshot.get("template_version") != TEMPLATE:
            raise ValueError("frozen system/template differs")
        invariant_config = config.model_dump(mode="json", exclude={
            "experiment_id", "seed", "samples_per_item"
        })
        current_signature = {
            "suite_sha256": report["suite_sha256"],
            "system_sha256": digest(snapshot["system"]),
            "template_version": snapshot["template_version"],
            "request_config": invariant_config,
        }
        if signature is not None and current_signature != signature:
            raise ValueError("incompatible frozen suite or request configuration")
        signature = current_signature
        for task in suite.tasks:
            for condition in config.conditions:
                key = task.id, condition.value
                group = groups.setdefault(key, {
                    "task_id": task.id, "condition": condition.value,
                    "planned_episodes": 0, "saved_stage_responses": 0,
                    "complete_initial_answers": 0, "completed_episodes": 0,
                    "initial_hashes": set(), "episode_references": [],
                })
                group["planned_episodes"] += config.samples_per_item
        temperatures = set()
        negotiations = set()
        model_labels = set()
        for episode in report["episodes"]:
            task_id, condition = episode["task_id"], episode["condition"]
            group = groups[task_id, condition]
            reference = {
                "experiment_id": experiment_id, "episode_id": episode["episode_id"],
                "sample_index": episode["sample_index"],
            }
            group["episode_references"].append(reference)
            group["saved_stage_responses"] += len(episode["answers"])
            group["completed_episodes"] += episode["collection_status"] == "complete"
            initial = episode["answers"]["initial"]
            group["complete_initial_answers"] += bool(initial["text"].strip()) and (
                initial["finish_reason"] == "stop"
            )
            group["initial_hashes"].add(initial["sha256"])
            for stage, record in episode["records"].items():
                request, response = record["request"], record["response"]
                temperatures.add(request["temperature"])
                model_labels.add(response["model"])
                negotiations.add(tuple(sorted(set(
                    response["raw_metadata"].get("negotiated_parameters", [])
                ))))
                text_index[task_id, condition, stage, digest(response["text"])].append(reference)
                seed_index[task_id, condition, stage, request["seed"]].append(reference)
        returned_models.update(model_labels)
        summaries.append({
            "database": str(database), "experiment_id": experiment_id,
            "base_seed": config.seed, "samples_per_task_condition": config.samples_per_item,
            "planned_episodes": report["planned_episodes"],
            "saved_stage_responses": report["saved_stage_responses"],
            "completed_episodes": report["completed_episodes"],
            "complete_collection": complete, "requested_temperatures": sorted(temperatures),
            "returned_model_labels": sorted(model_labels),
            "observed_negotiation_sets": [list(n) for n in sorted(negotiations)],
        })
    # Conservatively reject mixing returned model labels, even if requested names matched.
    if len(returned_models) > 1:
        raise ValueError("returned model labels differ across saved responses")
    for group in groups.values():
        group["unique_initial_texts"] = len(group.pop("initial_hashes"))
        group["accuracy"] = None
        group["independent_reviewed_episodes"] = 0

    def duplicates(index, field):
        return [
            {"task_id": task, "condition": condition, "stage": stage,
             field: value, "occurrences": refs}
            for (task, condition, stage, value), refs in sorted(index.items())
            if len(refs) > 1
        ]

    return {
        "protocol": "open-frozen-cohort-summary-v1",
        "observed_at_utc": datetime.now(UTC).isoformat(),
        "frozen_signature": signature,
        "cohorts": summaries,
        "complete_collection": all(s["complete_collection"] for s in summaries),
        "planned_episodes": sum(s["planned_episodes"] for s in summaries),
        "saved_stage_responses": sum(s["saved_stage_responses"] for s in summaries),
        "completed_episodes": sum(s["completed_episodes"] for s in summaries),
        "groups": [groups[key] for key in sorted(groups)],
        "exact_duplicate_answers": duplicates(text_index, "text_sha256"),
        "requested_seed_reuse": duplicates(seed_index, "requested_seed"),
        "accuracy": None,
        "independent_human_reviews": 0,
        "effective_temperature": None,
        "seed_honored": None,
        "independent_sample_claim": False,
        "limitations": [
            "Counts measure collection, not correct answers, certified difficulty or transfer.",
            "Requested temperature/seed are not evidence of the provider's effective sampling.",
            "Keep negotiation and cohort differences; no duplicate answers are discarded.",
            "Five completed cold starts is only a sample gate, not independent semantic review.",
            "Fixed evidence waves are not observations from the model's proposed queries.",
        ],
    }
