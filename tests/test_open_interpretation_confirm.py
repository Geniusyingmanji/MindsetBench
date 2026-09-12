"""Frozen matched repeat; sample collection is not independent semantic review."""

import json
from collections import Counter

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.models.prompt import Condition
from mindsetbench.open_tasks import build_open_prompt, digest, load_open_suite

PLAN = PROJECT_ROOT / "data/evaluations/depth-open-interpretation-confirm-20260911-plan.json"


def read_plan():
    return json.loads(PLAN.read_text())


def test_repeat_keeps_frozen_suite_and_matched_configuration():
    plan = read_plan()
    old = json.loads((PROJECT_ROOT / plan["replication"]["original_plan"]).read_text())
    assert plan["suite_sha256"] == old["suite_sha256"] == digest(
        load_open_suite(PROJECT_ROOT / plan["suite"])
    )
    for key in (
        "model", "conditions", "max_output_tokens_per_stage", "concurrency",
        "request_timeout_seconds", "max_retries",
    ):
        assert plan[key] == old[key]
    for key in ("experiment_id", "database", "base_seed"):
        assert plan[key] != old[key]
    assert plan["saved_stage_responses_at_registration"] == 0
    assert plan["accuracy"] is None


def test_repeat_seeds_are_disjoint_without_claiming_provider_support():
    plan = read_plan()
    suite = load_open_suite(PROJECT_ROOT / plan["suite"])

    def seeds(base, count):
        return {
            int(digest([base, task.id, condition, i, stage])[:8], 16)
            for task in suite.tasks
            for condition in plan["conditions"]
            for i in range(count)
            for stage in ("initial", "revision")
        }

    old = seeds(plan["replication"]["original_base_seed"], 2)
    new = seeds(plan["base_seed"], 3)
    assert len(old) == 16 and len(new) == 24 and old.isdisjoint(new)
    assert plan["parameter_provenance"]["effective_temperature"] is None
    assert plan["parameter_provenance"]["seed_honored"] is None


def test_repeat_budget_does_not_recount_previous_day_or_certify_difficulty():
    plan = read_plan()
    assert plan["date"] == "2026-09-11"
    assert plan["planned_stage_calls"] == 2 * 2 * 3 * 2 == 24
    assert plan["planned_episodes"] == 12
    assert plan["budget"]["round_new_candidates"] == 0
    assert plan["budget"]["prior_china_date_planned_calls"] == 0
    assert plan["budget"]["china_date_total_planned_calls"] == 24
    assert plan["planned_stage_calls"] <= 40
    assert plan["budget"]["china_date_total_planned_calls"] <= 160
    assert plan["replication"]["pooled_samples_per_task_condition_if_complete"] == 5
    assert not plan["evaluation"]["automatic_semantic_score"]
    assert not plan["evaluation"]["author_diagnostic_is_independent"]


def artifact(suffix):
    return json.loads(PLAN.with_name(
        f"depth-open-interpretation-confirm-20260911-{suffix}.json"
    ).read_text())


def test_first_stage_snapshot_keeps_missing_revisions_unscored():
    raw, plan = artifact("partial"), read_plan()
    assert raw["suite_sha256"] == plan["suite_sha256"]
    assert raw["saved_stage_responses"] == raw["nonempty_stop_stage_answers"] == 1
    assert raw["completed_episodes"] == 0 and raw["remaining_planned_stage_responses"] == 23
    assert raw["accuracy"] is None and raw["independent_human_reviews"] == 0
    assert len(raw["episodes"]) == 1
    e = raw["episodes"][0]
    assert e["correct"] is None and e["collection_status"] == "incomplete"
    assert set(e["answers"]) == {"initial"}
    a, p = e["answers"]["initial"], e["provenance"]["initial"]
    assert a["text"].strip() and a["finish_reason"] == "stop"
    assert digest(a["text"]) == a["sha256"]
    assert p["max_output_tokens"] == 16384
    assert p["requested_model"] == p["model"] == "gpt-5.6-sol"
    assert p["created_at"] == raw["snapshot_cutoff_last_saved_at"]
    assert p["seed"] == int(digest([
        plan["base_seed"], e["task_id"], e["condition"], e["sample_index"], "initial",
    ])[:8], 16)


def test_initial_note_is_answer_bound_and_not_a_full_episode_grade():
    raw, audit = artifact("partial"), artifact("partial-author-audit")
    assert audit["role"] == "author-diagnostic"
    assert audit["accuracy"] is audit["dimension_scores"] is None
    assert audit["coverage"] == {
        "complete_episodes_read": 0, "stage_answers_read": 1, "independent_human_reviews": 0
    }
    assert audit["episodes"] == [] and len(audit["initial_notes"]) == 1
    e, note = raw["episodes"][0], audit["initial_notes"][0]
    assert note["episode_id"] == e["episode_id"]
    assert audit["pending_revision_episode_ids"] == [e["episode_id"]]
    assert note["initial_sha256"] == e["answers"]["initial"]["sha256"]
    assert note["review_status"] == "initial-only-pending-revision"
    assert all(q in e["answers"]["initial"]["text"] for q in note["quotes"])
    assert "no_forced_binary_grade" in note["diagnostic_tags"]


def test_complete_export_preserves_partial_answers_without_claiming_review():
    raw, partial, plan = artifact("collected"), artifact("partial"), read_plan()
    suite = load_open_suite(PROJECT_ROOT / plan["suite"])
    tasks = {task.id: task for task in suite.tasks}
    assert raw["suite_sha256"] == plan["suite_sha256"]
    assert raw["saved_stage_responses"] == raw["nonempty_stop_stage_answers"] == 24
    assert raw["completed_episodes"] == raw["planned_episodes"] == 12
    assert raw["remaining_planned_stage_responses"] == 0
    assert raw["accuracy"] is None and raw["independent_human_reviews"] == 0
    groups = Counter((e["task_id"], e["condition"]) for e in raw["episodes"])
    assert len(groups) == 4 and set(groups.values()) == {3}
    by_id = {e["episode_id"]: e for e in raw["episodes"]}
    for old in partial["episodes"]:
        for stage, answer in old["answers"].items():
            assert by_id[old["episode_id"]]["answers"][stage] == answer
            assert by_id[old["episode_id"]]["provenance"][stage] == old["provenance"][stage]
    for e in raw["episodes"]:
        assert e["correct"] is None and e["collection_status"] == "complete"
        assert e["review_status"] == "pending-human-review"
        assert set(e["answers"]) == {"initial", "revision"}
        for stage, answer in e["answers"].items():
            assert answer["text"].strip() and answer["finish_reason"] == "stop"
            assert digest(answer["text"]) == answer["sha256"]
            p = e["provenance"][stage]
            assert p["max_output_tokens"] == 16384
            assert p["requested_model"] == p["model"] == "gpt-5.6-sol"
            assert p["seed"] == int(digest([
                plan["base_seed"], e["task_id"], e["condition"], e["sample_index"], stage,
            ])[:8], 16)
            prompt = build_open_prompt(
                suite, tasks[e["task_id"]], Condition(e["condition"]), stage,
                e["answers"]["initial"]["text"] if stage == "revision" else None,
            )
            assert p["prompt_sha256"] == prompt.prompt_sha256
            response = {"text": answer["text"], "finish_reason": answer["finish_reason"],
                        **{key: p[key] for key in (
                            "model", "input_tokens", "output_tokens", "latency_ms",
                            "provider_request_id", "raw_metadata",
                        )}}
            assert digest(response) == p["response_sha256"]


def test_pooled_five_samples_are_counts_not_difficulty_scores():
    pooled = artifact("pooled")
    assert pooled["complete_collection"]
    assert pooled["saved_stage_responses"] == 40 and pooled["completed_episodes"] == 20
    assert len(pooled["groups"]) == 4
    for group in pooled["groups"]:
        assert group["completed_episodes"] == group["complete_initial_answers"] == 5
        assert group["accuracy"] is None and group["independent_reviewed_episodes"] == 0
    assert pooled["accuracy"] is None and pooled["independent_human_reviews"] == 0
    assert pooled["effective_temperature"] is None and pooled["seed_honored"] is None
    assert not pooled["independent_sample_claim"]


def test_release_snapshot_separates_collection_from_documented_semantic_reading():
    progress = json.loads((
        PROJECT_ROOT / "data/evaluations/depth-open-20260912-progress.json"
    ).read_text())
    runs = progress["runs"]
    assert len({r["experiment_id"] for r in runs}) == len(runs) == 15
    assert sum(r["saved_stage_responses"] for r in runs) == 264
    assert sum(r["completed_episodes"] for r in runs) == 131
    assert progress["saved_stage_responses"] == 264 and progress["completed_episodes"] == 131
    assert sum(r["nonempty_stop_stages"] for r in runs) == 263
    assert sum(r["empty_stages"] for r in runs) == 1
    assert progress["documented_author_read_nonempty_stage_answers"] == 240
    assert progress["supplement_stage_answers_without_saved_author_diagnostic"] == 23
    assert progress["independent_human_reviews"] == 0 and progress["accuracy"] is None
    assert len(set(progress["sample_gate_met_open_task_ids"])) == 8
    for run in runs:
        assert digest(json.loads((PROJECT_ROOT / run["plan"]).read_text())) == run["plan_sha256"]
    for path in progress["artifacts"].values():
        assert (PROJECT_ROOT / path).is_file()
