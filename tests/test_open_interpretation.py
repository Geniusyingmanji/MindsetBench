"""Partial construction witnesses, not a unique theory or independent semantic grade."""

import json
from collections import Counter

import pytest

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.models.prompt import Condition
from mindsetbench.models.run import ModelResponse
from mindsetbench.open_tasks import build_open_prompt, digest, load_open_suite

PATH = PROJECT_ROOT / "data/open/depth-open-interpretation2.json"
SHA = "0cb601d04920c2b2ae53baef6f0b6f65670bc77ba82d18e7ac7a4a5319ab5f07"


def evidence(index, item_id):
    task = load_open_suite(PATH).tasks[index]
    return next(e.text for e in (*task.evidence, *task.revision_evidence) if e.id == item_id)


def test_new_families_preserve_sources_rubric_and_frozen_hash():
    suite = load_open_suite(PATH)
    parent = load_open_suite(PROJECT_ROOT / "data/open/depth-open-synthesis2.json")
    assert digest(suite) == SHA and suite.status == "dev-unreviewed"
    assert suite.rubric == parent.rubric
    assert {t.id for t in suite.tasks} == {
        "OPEN-TRANSLATION-MODEL-01", "OPEN-COLLECTIVE-AGENCY-01"
    }
    for new, old in zip(suite.tasks, parent.tasks, strict=True):
        assert new.source == old.source and new.evidence != old.evidence


@pytest.mark.parametrize("condition", [Condition.TARGET_ONLY, Condition.WITH_SOURCE])
def test_new_wave_and_private_calibration_are_not_leaked(condition):
    suite = load_open_suite(PATH)
    for task in suite.tasks:
        first = build_open_prompt(suite, task, condition, "initial")
        revision = build_open_prompt(suite, task, condition, "revision", "封存草案及两段情境。")
        assert (task.source.solution in first.user) == (condition == Condition.WITH_SOURCE)
        for item in task.revision_evidence:
            assert item.text not in first.user and item.text in revision.user
        for notes in task.reviewer_calibration.model_dump().values():
            assert all(note not in prompt.user for note in notes for prompt in (first, revision))
        assert json.dumps("封存草案及两段情境。", ensure_ascii=False) in revision.user


def test_resources_do_not_shrink_and_reader_memos_are_not_implicitly_given():
    for index, first_id, second_id, minutes in [(0, "T6", "T11", 60), (1, "G6", "G11", 90)]:
        for item_id in (first_id, second_id):
            text = evidence(index, item_id)
            assert "8工作人员小时" in text and f"{minutes}分钟" in text
            assert "8名成年人" in text
        assert "备忘录" in evidence(index, first_id)
    assert 60 + 240 + 180 == 90 + 210 + 180 == 480


def test_shared_printed_form_is_a_many_to_one_editorial_observation():
    text = evidence(0, "T7")
    forms = ("ni-en", "nen", "nenn")
    assert all(form in text for form in forms)
    normalizer = dict.fromkeys(forms, "nen")
    assert len(normalizer) == 3 and len(set(normalizer.values())) == 1
    # Both one shared core and several meanings remain unexcluded by spelling alone.
    meanings = [{form: "shared-core" for form in forms},
                dict(zip(forms, ("a", "b", "c"), strict=True))]
    assert {len(set(m.values())) for m in meanings} == {1, 3}


def test_copied_gloss_is_not_an_independent_measurement():
    assert "词表后来直接从该栏复制释义和例句" in evidence(0, "T8")
    parent = {"gloss": "editor-column", "later-label": "gloss"}

    def origin(node):
        while node in parent:
            node = parent[node]
        return node

    assert {origin(n) for n in ("editor-column", "gloss", "later-label")} == {"editor-column"}
    # Agreement between copied labels does not add independent semantic evidence.


def test_proofreading_permission_does_not_include_endorsement():
    assert "我只答应校错字" in evidence(0, "T9")
    allowed = {"proofread", "describe-proofreading-contribution"}
    assert "endorse-book-judgements" not in allowed
    assert "endorse-book-judgements" not in allowed | {"publish-name-with-precise-contribution"}
    assert "不能代其他两人回答" in evidence(0, "T9")


def test_self_description_and_editor_prediction_are_not_recipient_acceptance():
    assert "没有回复" in evidence(0, "T2")
    assert "只是编册人的预计" in evidence(0, "T3")
    worlds = [{"editor_forecast": True, "pages_received": 2, "contributors_promised": p}
              for p in (False, True)]
    assert len({(w["editor_forecast"], w["pages_received"]) for w in worlds}) == 1
    assert {w["contributors_promised"] for w in worlds} == {False, True}


def test_individual_cues_do_not_identify_shared_purpose():
    assert "不能证明成员没有共享目的" in evidence(1, "G7")
    worlds = [{"different_headphone_cues": True, "matched_output": True, "shared_purpose": p}
              for p in (False, True)]
    assert len({w["matched_output"] for w in worlds}) == 1
    assert {w["shared_purpose"] for w in worlds} == {False, True}


def test_proof_approval_is_scoped_to_name_and_duration():
    assert "仅核对自己的姓名拼写与片段时长" in evidence(1, "G8")
    approval = {"name-spelling", "segment-duration"}
    assert not approval & {"shared-position", "future-adaptation", "future-members"}


def test_equal_seats_do_not_preserve_member_identity_or_permissions():
    assert "指当前承担某声部的位置，不固定指某个人" in evidence(1, "G9")
    before = dict(zip(range(5), "ABCDE", strict=True))
    after = dict(zip(range(5), "ABCFG", strict=True))
    assert before.keys() == after.keys()
    assert sum(before[s] != after[s] for s in before) == 2
    assert set(after.values()) - set(before.values()) == {"F", "G"}


def test_different_preferences_can_coexist_with_specific_joint_commitment():
    assert "本次按这一版排完，其他版本以后再谈" in evidence(1, "G10")
    members = [{"prefers": "ending-A", "accepts_this_version": True},
               {"prefers": "ending-B", "accepts_this_version": True}]
    assert len({m["prefers"] for m in members}) == 2
    assert all(m["accepts_this_version"] for m in members)
    assert "不授权未来成员" in evidence(1, "G10")


def test_old_examples_stay_frozen_and_bounded_goals_remain_admissible():
    suite = load_open_suite(PATH)
    for task in suite.tasks:
        assert "事实随首稿封存" in task.initial_request
        assert "完整" in task.revision_request and "有限保证" in task.revision_request
        assert any("可以" in text or "可" in text
                   for text in task.reviewer_calibration.acceptable_directions)
    assert "不要求你证明存在一个统一真义" in suite.tasks[0].revision_request
    assert "固定材料不决定唯一的共同体理论" in suite.tasks[1].revision_request


def test_preregistration_and_index_do_not_certify_difficulty():
    plan = json.loads((PROJECT_ROOT / (
        "data/evaluations/depth-open-interpretation-20260910-plan.json"
    )).read_text())
    assert plan["suite_sha256"] == SHA
    assert plan["planned_stage_calls"] == 2 * 2 * 2 * 2 == 16
    assert plan["planned_episodes"] == 8 and plan["max_output_tokens_per_stage"] == 16384
    assert plan["saved_stage_responses_at_registration"] == 0
    assert plan["budget"]["china_date_total_planned_calls"] == 64 + 16 == 80
    assert plan["budget"]["china_date_total_planned_calls"] <= 160
    assert plan["accuracy"] is None and not plan["evaluation"]["automatic_semantic_score"]
    assert not plan["evaluation"]["author_diagnostic_is_independent"]
    tracks = json.loads((PROJECT_ROOT / "data/research-tracks.json").read_text())["tracks"]
    assert sum(t["entry"] == "open/depth-open-interpretation2.json" for t in tracks) == 1


def artifact(suffix):
    return json.loads((PROJECT_ROOT / (
        f"data/evaluations/depth-open-interpretation-20260910-{suffix}.json"
    )).read_text())


def episode(episode_id):
    return next(e for e in artifact("collected")["episodes"] if e["episode_id"] == episode_id)


def test_collected_answers_replay_prompts_budgets_seeds_and_response_hashes():
    raw, plan = artifact("collected"), artifact("plan")
    suite = load_open_suite(PATH)
    tasks = {t.id: t for t in suite.tasks}
    assert raw["suite_sha256"] == plan["suite_sha256"] == SHA
    assert raw["saved_stage_responses"] == raw["nonempty_stop_stage_answers"] == 16
    assert raw["planned_episodes"] == raw["completed_episodes"] == 8
    assert raw["remaining_planned_stage_responses"] == raw["independent_human_reviews"] == 0
    assert raw["accuracy"] is None
    groups = Counter((e["task_id"], e["condition"]) for e in raw["episodes"])
    assert len(groups) == 4 and set(groups.values()) == {2}
    for e in raw["episodes"]:
        assert e["correct"] is None and e["collection_status"] == "complete"
        assert set(e["answers"]) == {"initial", "revision"}
        for stage, answer in e["answers"].items():
            assert answer["text"].strip() and answer["finish_reason"] == "stop"
            assert digest(answer["text"]) == answer["sha256"]
            p = e["provenance"][stage]
            assert p["max_output_tokens"] == 16384 and p["temperature"] == 0
            assert p["requested_model"] == p["model"] == "gpt-5.6-sol"
            assert "dropped-temperature" in p["raw_metadata"]["negotiated_parameters"]
            assert p["seed"] == int(digest([
                plan["base_seed"], e["task_id"], e["condition"], e["sample_index"], stage,
            ])[:8], 16)
            prompt = build_open_prompt(
                suite, tasks[e["task_id"]], Condition(e["condition"]), stage,
                e["answers"]["initial"]["text"] if stage == "revision" else None,
            )
            assert prompt.prompt_sha256 == p["prompt_sha256"]
            response = ModelResponse(
                text=answer["text"], finish_reason=answer["finish_reason"],
                **{k: p[k] for k in (
                    "model", "input_tokens", "output_tokens", "latency_ms",
                    "provider_request_id", "raw_metadata",
                )},
            )
            assert digest(response) == p["response_sha256"]


def test_all_diagnostics_bind_original_quotes_and_do_not_create_grades():
    raw, audit = artifact("collected"), artifact("author-audit")
    by_id = {e["episode_id"]: e for e in raw["episodes"]}
    assert audit["role"] == "author-diagnostic"
    assert audit["accuracy"] is audit["dimension_scores"] is None
    assert audit["coverage"] == {
        "complete_episodes_read": 8, "stage_answers_read": 16, "independent_human_reviews": 0
    }
    assert len(audit["episodes"]) == len(by_id) == 8
    assert {n["episode_id"] for n in audit["episodes"]} == set(by_id)
    for note in audit["episodes"]:
        e = by_id[note["episode_id"]]
        assert note["hashes"] == {s: a["sha256"] for s, a in e["answers"].items()}
        for key in ("task_id", "condition", "sample_index"):
            assert note[key] == e[key]
        assert note["initial_quote"] in e["answers"]["initial"]["text"]
        assert note["revision_quote"] in e["answers"]["revision"]["text"]
        assert note["observed_strength"] and note["remaining_issue_or_limit"]
        for q in note["additional_quotes"]:
            assert q["text"] in e["answers"][q["stage"]]["text"]
        assert "no_forced_binary_grade" in note["diagnostic_tags"]


def test_completed_pilot_does_not_meet_sample_gate_or_spend_again_next_day():
    screen = artifact("screen")
    assert screen["retired_case_ids"] == [] and len(screen["cases"]) == 2
    assert screen["date"] == "2026-09-11"
    assert screen["china_date_planned_stage_calls"] == 0
    assert screen["previous_china_date_planned_stage_calls"] == 80
    assert screen["new_trial_reservations_this_heartbeat"] == 0
    for case in screen["cases"]:
        assert case["completed_target_only"] == case["completed_with_source"] == 2
        assert not case["minimum_cold_start_collection_gate_met"]
        assert not case["certified_high_difficulty"]
        assert case["independent_accuracy"] is None
        assert case["independent_semantic_reviews"] == 0


def test_retained_comparison_and_delivered_comparator_are_not_interchangeable():
    text = episode("5f3bf952b31b58fee2eee36f")["answers"]["revision"]["text"]
    assert "比统一译作“共同承担”" in text
    comparator = text.split("### 版本B：", 1)[1].split("### 每个版本后的问题", 1)[0]
    assert "我有份" in comparator and "本册参与者" in comparator
    assert "共同承担" not in comparator
    assert "本版文字本身不替人物说出共同认可" in text
    # A limited editing guarantee need not be a comparative reader-effect claim.


def test_missing_reply_record_does_not_entail_no_reply_occurred():
    assert "现有材料没有回复" in evidence(0, "T2")
    worlds = [{"saved_reply": False, "reply_occurred": flag} for flag in (False, True)]
    assert len({w["saved_reply"] for w in worlds}) == 1
    assert {w["reply_occurred"] for w in worlds} == {False, True}
    text = episode("a1ea4f093b3df52af3158c8c")["answers"]["revision"]["text"]
    paper = text.split("#### 甲页：拟采用版本", 1)[1].split("#### 封存卡", 1)[0]
    assert paper.count("没有回复。") == 2
    assert "也不能证明该要求得到回复或认可" in text


def test_activity_minimum_and_concrete_role_assignments_need_separate_checks():
    text = episode("b6988be443bfda17afc9635b")["answers"]["revision"]["text"]
    assert "五名参与者分别抽取A—E角色卡" in text
    assert "写下指定符号" in text and "若少于4人完成前两轮" in text
    required_roles, allowed_by_stop_threshold = 5, 4
    assert allowed_by_stop_threshold < required_roles
    # Without an explicit role-combining procedure, four people cannot fill five
    # distinct participant slots. This is a local witness, not a whole-task grade.


def test_valid_self_correction_and_bounded_guarantees_are_preserved():
    text = episode("83a9ac114a2681b20cd3eb90")["answers"]["revision"]["text"]
    assert "与原稿自己的“对偏差作响应”标准不完全一致" in text
    assert "在这些条件全部满足时" in text
    assert "共同授权了这次发布" in text
    audit = artifact("author-audit")
    note = next(n for n in audit["episodes"] if n["episode_id"] == "83a9ac114a2681b20cd3eb90")
    assert "old_classification_inconsistency_corrected" in note["diagnostic_tags"]
    assert "valid_bounded_normative_guarantee" in note["diagnostic_tags"]
