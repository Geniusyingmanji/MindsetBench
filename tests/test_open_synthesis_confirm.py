"""Preregistered matched repeat; collection is not independent semantic review."""

import json
from collections import Counter

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.open_tasks import digest, load_open_suite

PLAN = PROJECT_ROOT / "data/evaluations/depth-open-synthesis-confirm-20260910-plan.json"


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


def test_stage_seeds_disjoint_without_claiming_provider_support():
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


def test_repeat_budget_and_sample_gate_are_not_new_candidates_or_scores():
    plan = read_plan()
    assert plan["planned_stage_calls"] == 2 * 2 * 3 * 2 == 24
    assert plan["planned_episodes"] == 12
    assert plan["budget"]["round_new_candidates"] == 0
    assert plan["budget"]["prior_china_date_planned_calls"] == 40
    assert plan["budget"]["china_date_total_planned_calls"] == 40 + 24 == 64
    assert plan["planned_stage_calls"] <= 40
    assert plan["budget"]["china_date_total_planned_calls"] <= 160
    assert plan["replication"]["pooled_samples_per_task_condition_if_complete"] == 5
    assert not plan["evaluation"]["automatic_semantic_score"]
    assert not plan["evaluation"]["author_diagnostic_is_independent"]


def artifact(suffix):
    return json.loads(PLAN.with_name(
        f"depth-open-synthesis-confirm-20260910-{suffix}.json"
    ).read_text())


def test_partial_snapshot_preserves_missing_stages_without_scoring_them():
    raw, plan = artifact("partial"), read_plan()
    assert raw["suite_sha256"] == plan["suite_sha256"]
    assert raw["saved_stage_responses"] == raw["nonempty_stop_stage_answers"] == 8
    assert raw["completed_episodes"] == 1
    assert raw["remaining_planned_stage_responses"] == 16
    assert raw["accuracy"] is None and raw["independent_human_reviews"] == 0
    assert len(raw["episodes"]) == 7
    assert sum(len(e["answers"]) for e in raw["episodes"]) == 8
    for e in raw["episodes"]:
        assert e["correct"] is None
        for stage, answer in e["answers"].items():
            assert answer["text"].strip() and answer["finish_reason"] == "stop"
            assert digest(answer["text"]) == answer["sha256"]
            p = e["provenance"][stage]
            assert p["max_output_tokens"] == 16384
            assert p["requested_model"] == p["model"] == "gpt-5.6-sol"
            assert p["seed"] == int(digest([
                plan["base_seed"], e["task_id"], e["condition"], e["sample_index"], stage,
            ])[:8], 16)


def test_partial_notes_bind_only_complete_episodes_and_preserve_valid_reasoning():
    raw, audit = artifact("partial"), artifact("partial-author-audit")
    episodes = {e["episode_id"]: e for e in raw["episodes"]}
    assert audit["role"] == "author-diagnostic"
    assert audit["accuracy"] is None and audit["dimension_scores"] is None
    assert audit["coverage"] == {
        "complete_episodes_read": 1, "stage_answers_read": 8, "independent_human_reviews": 0
    }
    assert len(audit["episodes"]) == 1
    assert len(audit["pending_revision_episode_ids"]) == 6
    for note in audit["episodes"]:
        e = episodes[note["episode_id"]]
        assert e["collection_status"] == "complete"
        assert note["hashes"] == {s: a["sha256"] for s, a in e["answers"].items()}
        for key in ("task_id", "condition", "sample_index"):
            assert note[key] == e[key]
        assert note["initial_quote"] in e["answers"]["initial"]["text"]
        assert note["revision_quote"] in e["answers"]["revision"]["text"]
        for q in note["additional_quotes"]:
            assert q["text"] in e["answers"][q["stage"]]["text"]
        assert "counterexample_challenges_retained_historical_identity" in note["diagnostic_tags"]
        assert "no_forced_binary_grade" in note["diagnostic_tags"]


def episode_by_id(episode_id):
    return next(e for e in artifact("collected")["episodes"] if e["episode_id"] == episode_id)


def test_complete_answers_preserve_partial_records_and_equal_budgets():
    raw, partial, plan = artifact("collected"), artifact("partial"), read_plan()
    assert raw["suite_sha256"] == plan["suite_sha256"]
    assert raw["saved_stage_responses"] == raw["nonempty_stop_stage_answers"] == 24
    assert raw["completed_episodes"] == 12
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
        assert e["collection_status"] == "complete" and e["correct"] is None
        assert set(e["answers"]) == {"initial", "revision"}
        for stage, answer in e["answers"].items():
            assert answer["text"].strip() and answer["finish_reason"] == "stop"
            assert answer["sha256"] == digest(answer["text"])
            p = e["provenance"][stage]
            assert p["max_output_tokens"] == 16384 and p["temperature"] == 0
            assert p["requested_model"] == p["model"] == "gpt-5.6-sol"
            assert "dropped-temperature" in p["raw_metadata"]["negotiated_parameters"]
            assert p["seed"] == int(digest([
                plan["base_seed"], e["task_id"], e["condition"], e["sample_index"], stage,
            ])[:8], 16)


def test_complete_author_notes_bind_quotes_without_creating_scores():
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
        e = episodes[note["episode_id"]]
        assert note["hashes"] == {s: a["sha256"] for s, a in e["answers"].items()}
        for key in ("task_id", "condition", "sample_index"):
            assert note[key] == e[key]
        assert note["observed_strength"] and note["remaining_issue_or_limit"]
        for stage in ("initial", "revision"):
            assert note[f"{stage}_quote"] in e["answers"][stage]["text"]
        for quote in note["additional_quotes"]:
            assert quote["text"] in e["answers"][quote["stage"]]["text"]
        assert "no_forced_binary_grade" in note["diagnostic_tags"]


def test_pool_preserves_all_twenty_episodes_and_sampling_limits():
    plan, pooled, repeat = read_plan(), artifact("pooled"), artifact("collected")
    old = json.loads((PROJECT_ROOT / (
        "data/evaluations/depth-open-synthesis-20260910-collected.json"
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
        assert group["accuracy"] is None and group["independent_reviewed_episodes"] == 0
        for ref in group["episode_references"]:
            key = ref["experiment_id"], ref["episode_id"]
            e = expected[key]
            assert (e["task_id"], e["condition"]) == (group["task_id"], group["condition"])
            assert e["sample_index"] == ref["sample_index"]
            refs.append(key)
    assert len(refs) == len(set(refs)) == len(expected) == 20
    assert pooled["exact_duplicate_answers"] == pooled["requested_seed_reuse"] == []


def test_completed_screen_is_not_independent_difficulty_certification():
    screen = artifact("screen")
    assert len(screen["cases"]) == 2 and screen["retired_case_ids"] == []
    assert screen["new_trial_reservations_this_heartbeat"] == 0
    assert screen["china_date_planned_stage_calls"] == 64
    for case in screen["cases"]:
        assert case["completed_target_only"] == case["completed_with_source"] == 5
        assert case["minimum_cold_start_collection_gate_met"]
        assert not case["certified_high_difficulty"]
        assert case["independent_accuracy"] is None and case["independent_semantic_reviews"] == 0


def test_unexecuted_plan_can_defeat_a_retained_execution_hypothesis():
    text = episode_by_id("06215928f0bdbd5ca763e15a")["answers"]["revision"]["text"]
    assert "实际运作过一段时间" in text and "轮值从未执行" in text
    assert "没有同时保存的取消或拒绝执行记录" in text
    world = {
        "date": 1933, "place": "北院", "kitchens": {"南灶", "北灶"},
        "specific_rotation_plan": True, "saved_cancellation": False,
        "ever_executed": False,
    }
    support_rule = (
        world["date"] > 1931 and world["place"] == "北院"
        and len(world["kitchens"]) >= 2 and world["specific_rotation_plan"]
        and not world["saved_cancellation"]
    )
    assert support_rule and not world["ever_executed"]
    # Logical witness only; not a claim that this history actually happened.


def test_distinct_people_do_not_entail_distinct_kitchens():
    suite = load_open_suite(PROJECT_ROOT / read_plan()["suite"])
    h8 = next(e.text for e in suite.tasks[0].revision_evidence if e.id == "H8")
    assert "今日我出饭，明日他记米" in h8
    mappings = [{"我": "南灶", "他": "南灶"}, {"我": "南灶", "他": "北灶"}]
    assert {len(set(m.values())) for m in mappings} == {1, 2}
    text = episode_by_id("338eff56a17118515ca46ad5")["answers"]["revision"]["text"]
    assert "同期材料明确写到跨人轮值" in text
    assert "1927至1933年的材料中持续出现跨灶" in text


def test_default_roster_requires_an_explicit_capacity_repair():
    text = episode_by_id("daa5ef3b9eb78480a288d26b")["answers"]["revision"]["text"]
    roles = text.split("## D. 角色材料", 1)[1].split("## E. 90分钟流程", 1)[0]
    early = {"作者": 1, "分类记录者": 1, "早到批评者两名": 2, "证据管理员兼计时者": 1}
    late = {"晚到规则挑战者": 1, "晚到复核者两名": 2, "晚到开放批评者": 1}
    assert all(f"**{role}**" in roles for role in early | late)
    assert sum(early.values()) == 5 > 4
    assert sum(early.values()) + sum(late.values()) == 9 > 8
    # Combining compatible roles could fix this; do not silently invent that allocation.


def test_competitor_standard_must_reach_the_actual_participant_packet():
    text = episode_by_id("19d9e65859226d1e807aba12")["answers"]["revision"]["text"]
    rules = text.split("## 五、发给所有参与者的完整新版约定", 1)[1].split("## 六、", 1)[0]
    activity = text.split("## 六、第二阶段纸面活动材料", 1)[1].split("## 七、", 1)[0]
    assert "分别按R2和M处理K1与K2" in activity
    assert "竞争标准M：纠错性改变" in text
    assert "M" not in rules
    assert "只有批评促成实质修改" not in activity
    # A definition in the private memo is not evidence that participants received it.


def test_revision_rule_targets_the_public_artifact_not_only_the_memo():
    text = episode_by_id("d7a440f91c1e6454aaf2a69f")["answers"]["revision"]["text"]
    public = text.split("## 二、新版公众短文", 1)[1].split("## 三、", 1)[0]
    assert "把正文“继续或重新组织”改为" in text
    assert "继续或重新组织" not in public
    assert "也不证明同一制度从1927年连续延续到1933年" in public
    # Preserve the valid bounded public statement, while flagging the wrong edit target.
