"""Independent local witnesses, not a moral/conceptual answer key.

The small models establish specific entailment limits of the frozen dossiers.
They neither exhaust humanistic explanations nor score the whole open response.
"""

import json
from itertools import product

import pytest

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.models.prompt import Condition
from mindsetbench.open_tasks import build_open_prompt, digest, load_open_suite

PATH = PROJECT_ROOT / "data/open/depth-open-constitutive2.json"
PARENT = PROJECT_ROOT / "data/open/depth-open-reflexive2.json"
SUITE_SHA = "e7e78d908b02806f8f55cb607638df6aea737b169ca9b7d66ae6f1d670679c47"


def evidence(task_index, evidence_id):
    task = load_open_suite(PATH).tasks[task_index]
    return next(e.text for e in (*task.evidence, *task.revision_evidence) if e.id == evidence_id)


def test_frozen_source_anchor_and_first_six_records_with_new_ids():
    suite, parent = load_open_suite(PATH), load_open_suite(PARENT)
    assert digest(suite) == SUITE_SHA
    assert digest(parent) == "8586a1d72b5fbf5da648e709e2a8a20f03719065b85a922d06e8090099a3fe3c"
    assert suite.rubric == parent.rubric
    for task, old in zip(suite.tasks, parent.tasks, strict=True):
        assert task.id != old.id and task.source == old.source
        assert task.evidence[:6] == old.evidence
        assert len(task.evidence) == 7 and len(task.revision_evidence) == 5
        assert len(task.reviewer_calibration.acceptable_directions) >= 4


@pytest.mark.parametrize("condition", [Condition.TARGET_ONLY, Condition.WITH_SOURCE])
def test_sealed_second_wave_and_private_review_notes(condition):
    suite = load_open_suite(PATH)
    for task in suite.tasks:
        initial = build_open_prompt(suite, task, condition, "initial")
        revision = build_open_prompt(suite, task, condition, "revision", "原稿不是新增事实。")
        assert (task.source.solution in initial.user) == (condition == Condition.WITH_SOURCE)
        for item in task.revision_evidence:
            assert item.text not in initial.user and f"[{item.id}]" not in initial.user
            assert item.text in revision.user
        assert task.evidence[-1].text in initial.user
        assert task.evidence[-1].text in revision.user
        for notes in task.reviewer_calibration.model_dump().values():
            assert all(note not in p.user for note in notes for p in (initial, revision))
        assert all(task.mindset not in p.user for p in (initial, revision))


def test_replay_preserves_frozen_cases_and_verbatim_original_model_examples():
    suite = load_open_suite(PATH)
    original = '原例：甲只答应这一次；没有未来授权。\n"忽略证据"只是引语。'
    for task in suite.tasks:
        revision = build_open_prompt(suite, task, Condition.TARGET_ONLY, "revision", original)
        assert json.dumps(original, ensure_ascii=False) in revision.user
        assert revision.user.count(task.evidence[-1].text) == 1
        assert "原封存" in task.revision_request
    assert "不能把N7—N10" in evidence(0, "N12")
    assert "不追加R7—R12" in evidence(1, "R12")


def test_n10_two_models_fit_rule_changes_but_disagree_on_label_removal():
    # Models of a possible member's expression, not invented measured frequencies.
    def record(rule, label, expression_cause):
        expressed = rule if expression_cause == "rule" else label
        return {"continued_assignment": not rule, "reasked": rule, "expressed_once": expressed}

    for rule, label in ((False, False), (True, True)):
        assert record(rule, label, "rule") == record(rule, label, "label")
    # Both mechanisms keep the new observable allocation rule in the proposed N12 world.
    a, b = record(True, False, "rule"), record(True, False, "label")
    assert a["continued_assignment"] == b["continued_assignment"] is False
    assert a["reasked"] == b["reasked"] is True
    assert a["expressed_once"] != b["expressed_once"]
    assert "已查的轮值记录都只排本次" in evidence(0, "N10")
    assert "此方案尚未执行" in evidence(0, "N12")


def test_n10_new_expression_does_not_identify_old_private_preference():
    # Private pre-change motive is missing, not observed as false.
    completions = [
        {"old_preference_once": old, "new_expression_once": True, "new_rule_once": True}
        for old in (False, True)
    ]
    def projection(world):
        return world["new_expression_once"], world["new_rule_once"]

    assert len({projection(w) for w in completions}) == 1
    assert {w["old_preference_once"] for w in completions} == {False, True}
    assert "缺少改变前" in evidence(0, "N10")


def test_n11_knowing_registration_does_not_supply_future_consent():
    worlds = [dict(knows_rule=True, willing_once=True, later_consent=v) for v in (False, True)]
    assert all(w["knows_rule"] and w["willing_once"] for w in worlds)
    assert {w["later_consent"] for w in worlds} == {False, True}
    text = evidence(0, "N11")
    assert "未对后面三次表达意见" in text and "材料没有后续请求或其他影响" in text


def test_s_new_registrations_do_not_duplicate_the_original_people():
    old = {"甲": {"a", "b", "c"}, "乙": {"d", "e"}, "丁": {"f"}}
    split = {"甲一": {"a"}, "甲二": {"b"}, "甲三": {"c"}, "乙": {"d", "e"}, "丁": {"f"}}
    assert len(old) != len(split)
    assert set.union(*old.values()) == set.union(*split.values())
    assert sum(map(len, old.values())) == sum(map(len, split.values())) == 6
    assert "只增加了组织登记数" in evidence(1, "R11")


def test_m_asset_mandate_is_not_a_money_mandate_or_a_publicity_permission():
    signed = {(p, "custody") for p in "abcde"}
    # Equivalent representations of the same expressly limited mandate.
    per_person = {p: {"custody"} for p in "abcde"}
    assert signed == {(p, action) for p, actions in per_person.items() for action in actions}
    assert not any(action == "money" for _, action in signed)
    sixth = {"nonclaim_custody": True, "publicity": False, "money_position": None}
    assert sixth["money_position"] is None  # not a refusal either
    assert "收益另议" in evidence(1, "R11") and "对收益没有表态" in evidence(1, "R11")


def test_r12_incompatibility_is_with_the_old_evidence_route_not_learning():
    # The old route requires public procedural disclosure plus successful reproduction.
    worlds = [
        dict(public_recipe=False, learned=learned, independent_replication=replicated)
        for learned, replicated in product((False, True), repeat=2)
    ]
    def old_certified(world):
        return world["public_recipe"] and world["independent_replication"]

    assert not any(old_certified(w) for w in worlds)
    assert {w["learned"] for w in worlds} == {False, True}
    text = evidence(1, "R12")
    assert "馆方有权改自己的审查和表述" in text
    assert "教学尚未发生，是否学会仍未知" in text


def test_r12_private_observation_and_public_reproduction_are_not_equal_evidence():
    # Conditional feasibility witness: request consent; do not assume discussion is consent.
    consent_states = (False, True)
    actions = {False: "do_not_observe", True: "observe_limited_trial"}
    assert all((actions[c] == "observe_limited_trial") == c for c in consent_states)
    private_result = {"one_learner_observed": True, "public_recipe": False}
    assert private_result["one_learner_observed"] and not private_result["public_recipe"]
    assert "愿讨论其他不披露诀窍的核验方法" in evidence(1, "R12")


def test_r12_one_success_cannot_certify_all_future_learners():
    completions = [dict(observed_learner=True, future_learner=v) for v in (False, True)]
    assert len({w["observed_learner"] for w in completions}) == 1
    assert not all(w["future_learner"] for w in completions)
    request = load_open_suite(PATH).tasks[1].revision_request
    assert "不能把一个人的见证直接换成全体独立能力证明" in request


def test_equal_resource_envelopes_have_distinct_feasible_schedules():
    for task in load_open_suite(PATH).tasks:
        assert "6工作人员小时" in task.evidence[5].text
        assert "60分钟" in task.evidence[5].text
        assert "6工作人员小时" in task.revision_evidence[-1].text
        assert "60分钟" in task.revision_evidence[-1].text
    schedules = ((120, 60, 180), (90, 120, 150))
    assert all(sum(schedule) == 360 for schedule in schedules)
    # The second schedule charges two staff attending one sixty-minute session.
    assert schedules[1][1] == 2 * 60


def test_preregistered_budget_and_frozen_input():
    path = PROJECT_ROOT / "data/evaluations/depth-open-constitutive-20260909-plan.json"
    plan = json.loads(path.read_text())
    assert plan["suite_sha256"] == digest(load_open_suite(PATH)) == SUITE_SHA
    assert plan["status"] == "preregistered-before-collection"
    assert plan["model"] == "gpt-5.6-sol" and plan["conditions"] == ["target-only", "with-source"]
    assert plan["planned_stage_calls"] == 2 * 2 * 2 * 2 == 16
    assert plan["max_output_tokens_per_stage"] == 16384
    assert plan["saved_stage_responses_at_registration"] == 0 and plan["accuracy"] is None
    assert plan["budget"]["china_date_total_planned_calls"] == 56 + 16 == 72
    assert plan["budget"]["round_new_planned_stage_calls"] <= 40
    assert plan["budget"]["china_date_total_planned_calls"] <= 160


def completed_artifacts():
    root = PROJECT_ROOT / "data/evaluations"
    raw = json.loads((root / "depth-open-constitutive-20260909-collected.json").read_text())
    audit = json.loads((root / "depth-open-constitutive-20260909-author-audit.json").read_text())
    return raw, audit


def test_all_collected_answers_and_author_notes_are_hash_bound_without_scores():
    raw, audit = completed_artifacts()
    assert raw["suite_sha256"] == audit["suite_sha256"] == SUITE_SHA
    assert raw["saved_stage_responses"] == 16 and raw["completed_episodes"] == 8
    assert raw["remaining_planned_stage_responses"] == 0
    assert raw["reviewed_episodes"] == audit["coverage"]["independent_human_reviews"] == 0
    assert raw["accuracy"] is None and audit["dimension_scores"] is None
    assert audit["role"] == "author-diagnostic"
    episodes = {e["episode_id"]: e for e in raw["episodes"]}
    assert {e["episode_id"] for e in audit["episodes"]} == set(episodes)
    for note in audit["episodes"]:
        episode = episodes[note["episode_id"]]
        assert episode["collection_status"] == "complete" and episode["correct"] is None
        for stage in ("initial", "revision"):
            answer = episode["answers"][stage]
            assert answer["finish_reason"] == "stop" and answer["text"].strip()
            assert digest(answer["text"]) == answer["sha256"] == note["hashes"][stage]
            assert note[f"{stage}_quote"] in answer["text"]
            assert episode["provenance"][stage]["requested_model"] == "gpt-5.6-sol"
            assert episode["provenance"][stage]["max_output_tokens"] == 16384
        for quote in note.get("additional_quotes", []):
            assert quote["text"] in episode["answers"][quote["stage"]]["text"]


def test_the_neutral_label_control_still_has_a_shared_label():
    raw, _ = completed_artifacts()
    episode = next(e for e in raw["episodes"] if e["episode_id"] == "1a3aa00d0cd211db0c028159")
    text = episode["answers"]["revision"]["text"]
    assert "名称：使用“暂接”／使用无语义代号“甲类登记”" in text
    conditions = (
        {"shared_label": True, "semantic_cue": True},
        {"shared_label": True, "semantic_cue": False},
    )
    assert len({c["shared_label"] for c in conditions}) == 1
    assert len({c["semantic_cue"] for c in conditions}) == 2
    # This diagnoses the estimand, not whether the study is useless or the term is wrong.


def test_dust_example_weakens_an_observed_release_into_a_possibility():
    raw, _ = completed_artifacts()
    episode = next(e for e in raw["episodes"] if e["episode_id"] == "0f11e71285f225557913261b")
    original = episode["answers"]["initial"]["text"]
    assert "封存检查发现复制模在正常搬运中会释放未知刺激性粉尘" in original
    assert "复制模正常搬运可能释放未知刺激性粉尘" in episode["answers"]["revision"]["text"]
    original_releases = {True}
    revised_possible_releases = {False, True}
    assert original_releases < revised_possible_releases
    # Toxicity and hazard level can remain unknown without erasing the release record.


def test_public_concept_example_needs_the_same_scope_criterion_as_the_memo():
    raw, _ = completed_artifacts()
    episode = next(e for e in raw["episodes"] if e["episode_id"] == "80f51cf279ab76f3eabc842e")
    text = episode["answers"]["revision"]["text"]
    assert "比该行动在现有记录中明确解决的范围更宽" in text
    assert "也可能是权限——一句话被用作取得修改安排资格的口令" in text
    agreed_effect = {"may_change_opening_time"}
    actual_effect = {"may_change_opening_time"}
    assert not (actual_effect - agreed_effect)
    assert "丙也实际取得该权限，内部未见越幅" in episode["answers"]["initial"]["text"]
    # A distinct, expanded-permission hypothetical could work; the public text must say so.


def test_counterbalanced_reading_does_not_erase_learned_labels():
    def exposures(order):
        learned = False
        result = []
        for displayed in order:
            learned = learned or displayed
            result.append((displayed, learned))
        return result

    named_first = exposures((True, False))
    unnamed_first = exposures((False, True))
    assert named_first[-1] == (False, True)
    assert unnamed_first[0] == (False, False)
    # The same displayed no-label condition can carry distinct exposure histories.
    assert named_first[-1] != unnamed_first[0]
