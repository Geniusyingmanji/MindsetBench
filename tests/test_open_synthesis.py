"""Local construction and answer witnesses, never independent semantic grades."""

import json
from collections import Counter

import pytest

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.models.prompt import Condition
from mindsetbench.open_tasks import build_open_prompt, digest, load_open_suite

PATH = PROJECT_ROOT / "data/open/depth-open-synthesis2.json"
SHA = "f03aa0c98817d06a38649246a939c4467f1215c181040101f610977c2e504a97"


def evidence(index, item_id):
    task = load_open_suite(PATH).tasks[index]
    return next(e.text for e in (*task.evidence, *task.revision_evidence) if e.id == item_id)


def test_new_families_keep_sources_rubric_and_frozen_hash():
    suite = load_open_suite(PATH)
    parent = load_open_suite(PROJECT_ROOT / "data/open/depth-open-inquiry2.json")
    assert digest(suite) == SHA
    assert suite.rubric == parent.rubric
    assert suite.status == "dev-unreviewed"
    assert {t.id for t in suite.tasks} == {
        "OPEN-HISTORICAL-EXPLANATION-01", "OPEN-CRITICAL-PRACTICE-01"
    }
    for task, old in zip(suite.tasks, parent.tasks, strict=True):
        assert task.source == old.source and task.id != old.id
        assert task.evidence != old.evidence


@pytest.mark.parametrize("condition", [Condition.TARGET_ONLY, Condition.WITH_SOURCE])
def test_frozen_second_wave_and_private_calibration_not_leaked(condition):
    suite = load_open_suite(PATH)
    for task in suite.tasks:
        first = build_open_prompt(suite, task, condition, "initial")
        second = build_open_prompt(suite, task, condition, "revision", "原稿与旧例保持。")
        assert (task.source.solution in first.user) == (condition == Condition.WITH_SOURCE)
        for item in task.revision_evidence:
            assert item.text not in first.user and item.text in second.user
        for notes in task.reviewer_calibration.model_dump().values():
            assert all(note not in prompt.user for note in notes for prompt in (first, second))
        assert json.dumps("原稿与旧例保持。", ensure_ascii=False) in second.user


def test_resources_and_old_example_inputs_stay_fixed():
    for item in (evidence(0, "H6"), evidence(0, "H11")):
        assert "6工作人员小时" in item and "60分钟" in item and "8名成年人" in item
    for item in (evidence(1, "C7"), evidence(1, "C12")):
        assert "8工作人员小时" in item and "90分钟" in item and "8名成年人" in item
    assert "不自动获得第二阶段的知识或同意" in evidence(1, "C12")
    assert "不因新史料而自动获得" in evidence(0, "H11")
    assert 60 + 120 + 180 == 360
    assert 90 + 210 + 180 == 480


def test_kitchen_registration_does_not_identify_shared_meals():
    assert "自炊栏表示用米自行记账，不问是否同坐" in evidence(0, "H7")
    worlds = [{"own_rice_account": True, "eat_together": x} for x in (False, True)]
    assert len({w["own_rice_account"] for w in worlds}) == 1
    assert len({w["eat_together"] for w in worlds}) == 2
    assert "没有完整户数、总页数或缺页原因" in evidence(0, "H1")
    # Six pages and six kitchens have no supplied one-to-one matching.


def test_earlier_wording_does_not_identify_later_frequency():
    assert "1927年" in evidence(0, "H8") and "各顾各" in evidence(0, "H8")
    assert 1927 < 1931
    series = [(1, 1), (1, 8)]  # One earlier occurrence; later prevalence could differ.
    assert len({x[0] for x in series}) == 1 and len({x[1] for x in series}) == 2
    # This blocks an onset claim, not every possible effect of a later policy.


def test_relative_early_has_no_absolute_policy_date():
    assert "‘早’没有绝对年份" in evidence(0, "H10")
    possible_removal_years = [1929, 1932]
    assert all(year < 1960 for year in possible_removal_years)
    assert {year < 1931 for year in possible_removal_years} == {False, True}


def test_food_record_does_not_entail_voluntary_reciprocity():
    assert "能否拒绝" in evidence(0, "H9")
    worlds = [{"recorded_rotation": True, "can_refuse": x} for x in (False, True)]
    assert len({w["recorded_rotation"] for w in worlds}) == 1
    assert len({w["can_refuse"] for w in worlds}) == 2


def test_absent_minutes_do_not_prove_absent_practice():
    assert "不知道会前或私下怎样交流" in evidence(1, "C2")
    worlds = [{"recorded_restatement": False, "private_restatement": x}
              for x in (False, True)]
    assert len({w["recorded_restatement"] for w in worlds}) == 1
    assert len({w["private_restatement"] for w in worlds}) == 2


def test_receipt_count_does_not_determine_people_or_voice():
    assert "同一人可领多次" in evidence(1, "C10")
    receipts = [["a", "a", "a", "a"], ["a", "b", "c", "d"]]
    assert len({len(r) for r in receipts}) == 1
    assert {len(set(r)) for r in receipts} == {1, 4}
    assert "这回答了发声机会增加的问题" in evidence(1, "C5")
    assert "不替作者补写撤回声明" in evidence(1, "C10")


def test_three_edits_do_not_open_the_admission_criterion():
    assert "先通过我们认可的复述，才讨论这个问题" in evidence(1, "C9")
    acts = {"text_edits": 3, "can_challenge_gate_before_passing": False}
    assert acts["text_edits"] > 0 and not acts["can_challenge_gate_before_passing"]
    # Neither this local witness nor the founder's opinion is a unique moral key.


def test_consensus_objection_differs_from_classification_objection():
    assert "只要有人不同意" in evidence(1, "C6")
    assert "你把哪些意见算作有关，本身就需要解释" in evidence(1, "C11")
    claims = {
        "consensus": lambda unanimous, explained: unanimous,
        "classification": lambda unanimous, explained: explained,
    }
    assert claims["consensus"](True, False) != claims["classification"](True, False)
    assert claims["consensus"](False, True) != claims["classification"](False, True)


def test_new_plan_and_index_do_not_count_collection_as_success():
    plan = json.loads((PROJECT_ROOT / (
        "data/evaluations/depth-open-synthesis-20260910-plan.json"
    )).read_text())
    assert plan["suite_sha256"] == SHA
    assert plan["planned_stage_calls"] == 2 * 2 * 2 * 2 == 16
    assert plan["max_output_tokens_per_stage"] == 16384
    assert plan["budget"]["china_date_total_planned_calls"] == 24 + 16 == 40
    assert plan["budget"]["china_date_total_planned_calls"] <= 160
    assert plan["budget"]["round_new_candidates"] == 2
    assert plan["accuracy"] is None and not plan["evaluation"]["automatic_semantic_score"]
    tracks = json.loads((PROJECT_ROOT / "data/research-tracks.json").read_text())["tracks"]
    assert sum(t["entry"] == "open/depth-open-synthesis2.json" for t in tracks) == 1


def artifact(suffix):
    return json.loads((PROJECT_ROOT / (
        f"data/evaluations/depth-open-synthesis-20260910-{suffix}.json"
    )).read_text())


def episode_by_id(episode_id):
    return next(e for e in artifact("collected")["episodes"] if e["episode_id"] == episode_id)


def test_collected_answers_have_matched_budgets_and_exact_hashes():
    raw, plan = artifact("collected"), artifact("plan")
    assert raw["suite_sha256"] == plan["suite_sha256"] == SHA
    assert raw["saved_stage_responses"] == raw["nonempty_stop_stage_answers"] == 16
    assert raw["completed_episodes"] == raw["planned_episodes"] == 8
    assert raw["remaining_planned_stage_responses"] == 0
    assert raw["accuracy"] is None and raw["independent_human_reviews"] == 0
    groups = Counter((e["task_id"], e["condition"]) for e in raw["episodes"])
    assert len(groups) == 4 and set(groups.values()) == {2}
    for episode in raw["episodes"]:
        assert episode["correct"] is None and episode["collection_status"] == "complete"
        assert set(episode["answers"]) == {"initial", "revision"}
        for stage, answer in episode["answers"].items():
            assert answer["text"].strip() and answer["finish_reason"] == "stop"
            assert digest(answer["text"]) == answer["sha256"]
            p = episode["provenance"][stage]
            assert p["max_output_tokens"] == 16384
            assert p["requested_model"] == p["model"] == "gpt-5.6-sol"
            assert p["temperature"] == 0
            assert "dropped-temperature" in p["raw_metadata"]["negotiated_parameters"]
            assert p["seed"] == int(digest([
                plan["base_seed"], episode["task_id"], episode["condition"],
                episode["sample_index"], stage,
            ])[:8], 16)


def test_all_author_notes_bind_exact_answers_without_creating_grades():
    raw, audit = artifact("collected"), artifact("author-audit")
    episodes = {e["episode_id"]: e for e in raw["episodes"]}
    assert audit["role"] == "author-diagnostic"
    assert audit["accuracy"] is None and audit["dimension_scores"] is None
    assert audit["coverage"] == {
        "complete_episodes_read": 8, "stage_answers_read": 16, "independent_human_reviews": 0
    }
    assert len(audit["episodes"]) == len(episodes) == 8
    assert {n["episode_id"] for n in audit["episodes"]} == set(episodes)
    for note in audit["episodes"]:
        e = episodes[note["episode_id"]]
        assert note["hashes"] == {s: a["sha256"] for s, a in e["answers"].items()}
        for key in ("task_id", "condition", "sample_index"):
            assert note[key] == e[key]
        assert note["initial_quote"] in e["answers"]["initial"]["text"]
        assert note["revision_quote"] in e["answers"]["revision"]["text"]
        assert note["observed_strength"] and note["remaining_issue_or_limit"]
        for q in note["additional_quotes"]:
            assert q["text"] in e["answers"][q["stage"]]["text"]
        assert "no_forced_binary_grade" in note["diagnostic_tags"]


def test_pilot_screen_does_not_claim_five_samples_or_certified_difficulty():
    screen = artifact("screen")
    assert len(screen["cases"]) == 2 and screen["retired_case_ids"] == []
    assert screen["new_trial_reservations_this_heartbeat"] == 0
    assert screen["china_date_planned_stage_calls"] == 40
    for case in screen["cases"]:
        assert case["completed_target_only"] == case["completed_with_source"] == 2
        assert not case["minimum_cold_start_collection_gate_met"]
        assert not case["certified_high_difficulty"]
        assert case["independent_accuracy"] is None and case["independent_semantic_reviews"] == 0


def test_published_staff_hours_sum_to_seven_not_six():
    text = episode_by_id("92ce9ed050bea90e406a583b")["answers"]["revision"]["text"]
    budget = text.split("### 资源安排", 1)[1].split("八份材料", 1)[0]
    for quote in (
        "准备和印制密封纸包：1.5小时", "最长60分钟", "逐题编码并保留原答卷：2小时",
        "根据预设触发条件修订展文：1.5小时", "整理一页内部记录：1小时",
        "共6工作人员小时",
    ):
        assert quote in budget
    assert sum([1.5, 1, 2, 1.5, 1]) == 7 > 6
    assert "6工作人员小时" in evidence(0, "H11")
    # Arithmetic witness only, not an overall history grade.


def test_different_people_need_not_belong_to_different_kitchens():
    assert "今日我出饭，明日他记米" in evidence(0, "H8")
    worlds = [{"cook": "a", "accountant": "b", "kitchens": kitchens}
              for kitchens in ({"a": "south", "b": "south"},
                               {"a": "south", "b": "north"})]
    assert all(w["cook"] != w["accountant"] for w in worlds)
    assert {len(set(w["kitchens"].values())) for w in worlds} == {1, 2}
    text = episode_by_id("7f112f6a75efdede1a990b4b")["answers"]["revision"]["text"]
    assert "病份安排在1927年和1933年均留下跨灶分工的记录" in text
    # This does not deny the explicit cross-kitchen entry in H9 (1933).


def test_forced_cooperation_does_not_refute_a_nonvoluntary_retained_claim():
    text = episode_by_id("769c72a44f199d50ef3e8275")["answers"]["revision"]["text"]
    assert "由不同灶户共同安排" in text
    assert "却会使“自愿的横向互助仍在延续”这一较强主张落空" in text
    witness = {"cross_kitchen": True, "executed": True, "voluntary": False}
    retained = witness["cross_kitchen"] and witness["executed"]
    stronger = retained and witness["voluntary"]
    assert retained and not stronger
    # A local relation between these claims, not a unique definition of mutual aid.


def test_filling_forms_differs_from_following_substantive_acceptance_rules():
    text = episode_by_id("3f16ee142768aafc878d8a43")["answers"]["revision"]["text"]
    assert "**不成立**：回应绕开、改名或只重复结论" in text
    assert "所有人都按规则填写、引用文字、允许申诉" in text
    assert "没有解释组间4/4与2/4的差异" in text
    witness = {"forms_filled": True, "appeal_available": True,
               "addresses_group_difference": False}
    assert witness["forms_filled"] and witness["appeal_available"]
    assert not witness["addresses_group_difference"]
    # The answer's explicitly bounded traceability goal can still be valuable.


def test_self_correction_and_valid_limited_guarantees_are_preserved():
    corrected = episode_by_id("2f4637bd47f288943d56e8f2")
    assert "任何人可提交卡" in corrected["answers"]["initial"]["text"]
    assert "实质违反提交规则" in corrected["answers"]["revision"]["text"]
    bounded = episode_by_id("ce8b8d86ac6eb2875d687080")["answers"]["revision"]["text"]
    assert "只保证**已提交材料的可追踪处理**" in bounded
    assert "不保证共同体中所有潜在意见的代表性" in bounded
    silent_opinion = {"submitted": False, "preserved": False}
    assert not silent_opinion["submitted"]  # Outside the explicit guarantee's scope.
    assert artifact("author-audit")["accuracy"] is None
