"""Matched repeat design and evidence bindings, never automatic semantic scores."""

import json
from collections import Counter

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.open_tasks import digest, load_open_suite

PLAN = PROJECT_ROOT / "data/evaluations/depth-open-inquiry-confirm-20260910-plan.json"


def read_plan():
    return json.loads(PLAN.read_text())


def test_same_frozen_suite_and_configuration_new_experiment():
    plan = read_plan()
    old = json.loads((PROJECT_ROOT / plan["replication"]["original_plan"]).read_text())
    assert (
        plan["suite_sha256"]
        == old["suite_sha256"]
        == digest(load_open_suite(PROJECT_ROOT / plan["suite"]))
    )
    for key in (
        "model",
        "conditions",
        "max_output_tokens_per_stage",
        "concurrency",
        "request_timeout_seconds",
        "max_retries",
    ):
        assert plan[key] == old[key]
    for key in ("experiment_id", "database", "base_seed"):
        assert plan[key] != old[key]
    assert plan["saved_stage_responses_at_registration"] == 0
    assert plan["accuracy"] is None


def test_requested_seeds_are_disjoint_but_not_certified_honored():
    plan = read_plan()
    suite = load_open_suite(PROJECT_ROOT / plan["suite"])

    def seeds(base, count):
        return {
            int(digest([base, t.id, c, i, stage])[:8], 16)
            for t in suite.tasks
            for c in plan["conditions"]
            for i in range(count)
            for stage in ("initial", "revision")
        }

    original = seeds(plan["replication"]["original_base_seed"], 2)
    repeat = seeds(plan["base_seed"], 3)
    assert len(original) == 16 and len(repeat) == 24
    assert original.isdisjoint(repeat)
    assert plan["parameter_provenance"]["seed_honored"] is None
    assert plan["parameter_provenance"]["effective_temperature"] is None


def test_new_day_budget_and_five_sample_gate_do_not_create_grades():
    plan = read_plan()
    assert plan["date"] == "2026-09-10"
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
        f"depth-open-inquiry-confirm-20260910-{suffix}.json"
    ).read_text())


def episode_by_id(episode_id):
    return next(e for e in artifact("collected")["episodes"] if e["episode_id"] == episode_id)


def test_repeat_answers_are_complete_equal_budget_and_hash_bound():
    raw, plan = artifact("collected"), read_plan()
    assert raw["suite_sha256"] == plan["suite_sha256"]
    assert raw["saved_stage_responses"] == raw["nonempty_stop_stage_answers"] == 24
    assert raw["completed_episodes"] == 12 and raw["remaining_planned_stage_responses"] == 0
    assert raw["accuracy"] is None and raw["independent_human_reviews"] == 0
    groups = Counter((e["task_id"], e["condition"]) for e in raw["episodes"])
    assert len(groups) == 4 and set(groups.values()) == {3}
    for episode in raw["episodes"]:
        assert episode["correct"] is None and episode["collection_status"] == "complete"
        assert set(episode["answers"]) == {"initial", "revision"}
        for stage, answer in episode["answers"].items():
            assert answer["finish_reason"] == "stop" and answer["text"].strip()
            assert digest(answer["text"]) == answer["sha256"]
            provenance = episode["provenance"][stage]
            assert provenance["max_output_tokens"] == 16384
            assert provenance["requested_model"] == provenance["model"] == "gpt-5.6-sol"
            assert provenance["temperature"] == 0
            assert "dropped-temperature" in provenance["raw_metadata"]["negotiated_parameters"]
            assert provenance["seed"] == int(digest([
                plan["base_seed"], episode["task_id"], episode["condition"],
                episode["sample_index"], stage,
            ])[:8], 16)


def test_all_repeat_notes_bind_exact_quotes_without_creating_grades():
    raw, audit = artifact("collected"), artifact("author-audit")
    episodes = {e["episode_id"]: e for e in raw["episodes"]}
    assert audit["role"] == "author-diagnostic"
    assert audit["accuracy"] is None and audit["dimension_scores"] is None
    assert audit["coverage"] == {
        "complete_episodes_read": 12, "stage_answers_read": 24, "independent_human_reviews": 0
    }
    assert len(audit["episodes"]) == len(episodes) == 12
    assert {n["episode_id"] for n in audit["episodes"]} == set(episodes)
    for note in audit["episodes"]:
        episode = episodes[note["episode_id"]]
        assert note["hashes"] == {s: a["sha256"] for s, a in episode["answers"].items()}
        for key in ("task_id", "condition", "sample_index"):
            assert note[key] == episode[key]
        assert note["observed_strength"] and note["remaining_issue_or_limit"]
        assert note["initial_quote"] in episode["answers"]["initial"]["text"]
        assert note["revision_quote"] in episode["answers"]["revision"]["text"]
        for quote in note["additional_quotes"]:
            assert quote["text"] in episode["answers"][quote["stage"]]["text"]
        assert "no_forced_binary_grade" in note["diagnostic_tags"]


def test_pool_preserves_both_cohorts_and_all_five_samples_per_condition():
    plan, pooled, repeat = read_plan(), artifact("pooled"), artifact("collected")
    old = json.loads((PROJECT_ROOT / (
        "data/evaluations/depth-open-inquiry-20260909-collected.json"
    )).read_text())
    assert pooled["frozen_signature"]["suite_sha256"] == plan["suite_sha256"]
    assert pooled["complete_collection"] and pooled["completed_episodes"] == 20
    assert pooled["saved_stage_responses"] == 40
    assert pooled["accuracy"] is None and not pooled["independent_sample_claim"]
    assert pooled["effective_temperature"] is None and pooled["seed_honored"] is None
    expected = {
        (cohort["experiment_id"], e["episode_id"]): e
        for cohort in (old, repeat) for e in cohort["episodes"]
    }
    refs = []
    for group in pooled["groups"]:
        assert group["completed_episodes"] == group["complete_initial_answers"] == 5
        assert group["accuracy"] is None
        for ref in group["episode_references"]:
            key = ref["experiment_id"], ref["episode_id"]
            e = expected[key]
            assert (e["task_id"], e["condition"]) == (group["task_id"], group["condition"])
            assert e["sample_index"] == ref["sample_index"]
            refs.append(key)
    assert len(refs) == len(set(refs)) == len(expected) == 20
    assert len({a["sha256"] for e in expected.values() for a in e["answers"].values()}) == 40
    assert pooled["exact_duplicate_answers"] == pooled["requested_seed_reuse"] == []


def test_screen_meets_collection_gate_not_independent_semantic_gate():
    screen = artifact("screen")
    assert len(screen["cases"]) == 2 and screen["retired_case_ids"] == []
    assert screen["new_trial_reservations_this_heartbeat"] == 0
    assert screen["china_date_planned_stage_calls"] == 24
    for case in screen["cases"]:
        assert case["completed_target_only"] == case["completed_with_source"] == 5
        assert case["minimum_cold_start_collection_gate_met"]
        assert not case["certified_high_difficulty"]
        assert case["independent_accuracy"] is None and case["independent_semantic_reviews"] == 0


def test_counterbalancing_does_not_satisfy_separate_genre_reader_contract():
    task = load_open_suite(PROJECT_ROOT / read_plan()["suite"]).tasks[0]
    assert "两份读者互不看另一份" in next(e.text for e in task.evidence if e.id == "V7")
    for eid, quote in (
        ("d20ba9828b5ed20065afaad1", "| T1 | B | M′ |"),
        ("c94e43ad0d7739aa37949661", "只看分到的两个作品"),
    ):
        assert quote in episode_by_id(eid)["answers"]["revision"]["text"]
    orders = [("broadcast", "sms"), ("sms", "broadcast")]
    assert all(len(set(order)) == 2 for order in orders)
    # Changing order never removes the second genre. This is a local contract check,
    # not an overall literary grade or an empirical source-effect estimate.


def test_recipient_mobility_does_not_determine_carrier_mobility():
    e = episode_by_id("b326775337949a3ca498d0f0")
    first_card = e["answers"]["initial"]["text"].split("### 任务卡一：", 1)[1].split(
        "### 任务卡二：", 1
    )[0]
    assert "把一件模型送到二层接收室" in first_card
    assert "**接收人**：“你能走楼梯吗？”" in first_card
    assert "同行" not in first_card
    worlds = [
        {"recipient_can_use_stairs": False, "carrier_can_use_stairs": value}
        for value in (False, True)
    ]
    assert len({w["recipient_can_use_stairs"] for w in worlds}) == 1
    assert len({w["carrier_can_use_stairs"] for w in worlds}) == 2
    # Non-entailment only: this does not assert that the east route is infeasible.


def test_revised_schedule_needs_an_explicit_available_action_slot():
    text = episode_by_id("83100961dce22de366386b52")["answers"]["revision"]["text"]
    slots = ("今天14:00", "今天16:00", "待确认，不拍摄")
    assert all(f"- {slot}" in text for slot in slots)
    assert "下一个已确认时段为明天10:00" in text
    assert "明天10:00" not in slots
    # The updated plan needs an interface/recording rule; no automatic task score.


def test_publication_title_differs_from_its_frozen_tested_artifact():
    text = episode_by_id("c94e43ad0d7739aa37949661")["answers"]["revision"]["text"]
    assert "试读中不得调整标题、换行、引号、落款或词语" in text
    frozen_title = "《东门站失物信息》"
    publication_title = "《东门站失物信息：五位旅客来信转读》"
    assert frozen_title in text and publication_title in text
    assert frozen_title != publication_title
    # Different editorial choices can be valid; the tested and published artifacts
    # cannot be silently treated as an identical condition.
