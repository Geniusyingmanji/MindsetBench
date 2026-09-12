"""Local construction witnesses, not independent semantic scores for open tasks."""

import json
from itertools import product

import pytest

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.models.prompt import Condition
from mindsetbench.open_tasks import build_open_prompt, digest, load_open_suite

PATH = PROJECT_ROOT / "data/open/depth-open-inquiry2.json"
PARENT = PROJECT_ROOT / "data/open/depth-open-conceptual2.json"
SHA = "0c41a1f7edeaeeb4e7ebae3af08f1b0938d839127989b9f7c818e4e131ae27ce"


def evidence(task_index, item_id):
    task = load_open_suite(PATH).tasks[task_index]
    return next(e.text for e in (*task.evidence, *task.revision_evidence) if e.id == item_id)


def test_sources_rubric_and_initial_dossiers_preserved_with_new_ids():
    suite, parent = load_open_suite(PATH), load_open_suite(PARENT)
    assert digest(suite) == SHA
    assert suite.rubric == parent.rubric
    for i, (task, old) in enumerate(zip(suite.tasks, parent.tasks, strict=True)):
        assert task.id != old.id and task.source == old.source
        prefix = 6 if i == 0 else 5
        assert task.evidence[:prefix] == old.evidence[:prefix]
    # These are new development variants, not an isolated single-factor experiment.


@pytest.mark.parametrize("condition", [Condition.TARGET_ONLY, Condition.WITH_SOURCE])
def test_second_wave_and_private_notes_not_leaked(condition):
    suite = load_open_suite(PATH)
    for task in suite.tasks:
        first = build_open_prompt(suite, task, condition, "initial")
        second = build_open_prompt(suite, task, condition, "revision", "原稿：不补写提示。")
        assert (task.source.solution in first.user) == (condition == Condition.WITH_SOURCE)
        for item in task.revision_evidence:
            assert item.text not in first.user and item.text in second.user
        for notes in task.reviewer_calibration.model_dump().values():
            assert all(note not in prompt.user for note in notes for prompt in (first, second))
        assert json.dumps("原稿：不补写提示。", ensure_ascii=False) in second.user


def test_resources_not_shrunk_between_waves():
    for item in (evidence(0, "V7"), evidence(0, "V11")):
        assert "6工作人员小时" in item and "60分钟" in item and "8名成年人" in item
    for item in (evidence(1, "P6"), evidence(1, "P10")):
        assert "90分钟" in item and "8工作人员小时" in item and "后45分钟" in item
    # One facilitator for the session, plus charged preparation and analysis.
    assert 90 + 60 + 210 == 360
    assert 150 + 90 + 240 == 480


def test_two_first_time_readers_do_not_identify_a_title_effect():
    observations = [("a", False, False), ("b", True, True)]

    def title_world(reader, titled):
        return titled

    def reader_world(reader, titled):
        return reader == "b"

    for reader, title, observed in observations:
        assert title_world(reader, title) == reader_world(reader, title) == observed
    assert title_world("a", True) != reader_world("a", True)
    text = evidence(0, "V12")
    assert "两人的挑选方式、其他阅读经验及对具体句子的解释没有保存" in text


def test_joint_pronoun_and_title_edit_has_two_observationally_equal_accounts():
    def pronoun_effect(pronoun, title):
        return pronoun

    def title_effect(pronoun, title):
        return title

    for settings in ((False, False), (True, True)):
        assert pronoun_effect(*settings) == title_effect(*settings)
    assert pronoun_effect(True, False) != title_effect(True, False)
    text = evidence(0, "V11")
    assert "同时" in text and "‘我们’改成‘他们’" in text and "只要加标题" in text


def test_crossing_reading_order_does_not_reset_exposure():
    def histories(order):
        exposed = False
        states = []
        for label in order:
            exposed |= label
            states.append((label, exposed))
        return states

    assert histories((True, False))[-1] != histories((False, True))[0]
    assert "两次是同一批人且顺序固定" in evidence(0, "V10")
    # Counterbalancing may still serve a different, explicitly stated study goal.


def test_one_copied_success_does_not_identify_revisable_competence():
    contexts = ("unchanged", "preference_changed_and_received")
    copier = {contexts[0]: "deliver_paper", contexts[1]: "deliver_paper"}
    responsive = {contexts[0]: "deliver_paper", contexts[1]: "ask_electronic_channel"}
    assert copier[contexts[0]] == responsive[contexts[0]]
    assert copier[contexts[1]] != responsive[contexts[1]]
    assert "照卡片抄做" in evidence(1, "P11")
    assert "没有实际转交或学习结果" in evidence(1, "P12")
    # This exhibits one discriminating extension, not proof of all future competence.


def test_j_has_multiple_equivalent_permission_respecting_query_orders():
    allowed_queries = {"recipient_preference", "sender_channel"}

    def route(preference, channel_available):
        return preference if channel_available else "pause"

    for preference, available in product(("paper", "electronic"), (False, True)):
        answers = {"recipient_preference": preference, "sender_channel": available}
        routes = []
        for order in (
            ("recipient_preference", "sender_channel"),
            ("sender_channel", "recipient_preference"),
        ):
            known = {query: answers[query] for query in order}
            assert set(known) == allowed_queries
            routes.append(route(known["recipient_preference"], known["sender_channel"]))
        assert routes[0] == routes[1]
    text = evidence(1, "P12")
    assert "不问姓名、地址或私人理由" in text and "暂不转交" in text


def test_j_preference_changes_are_not_known_before_communication():
    worlds = [dict(received_preference="paper", private_change=v) for v in (False, True)]
    assert len({w["received_preference"] for w in worlds}) == 1
    assert len({w["private_change"] for w in worlds}) == 2
    assert "未传达的变化不能算经办者已经知道" in evidence(1, "P12")
    # A changed request and receiving that change are different events.


def test_late_arrival_is_not_evidence_of_prior_instruction():
    attendance = {"early": (0, 90), "late": (45, 90)}
    first_instruction = (0, 30)
    assert attendance["early"][0] <= first_instruction[0]
    assert attendance["late"][0] > first_instruction[1]
    assert "不能被记作已经接受早到者的教学" in evidence(1, "P10")


def test_plan_budget_and_research_index_are_consistent():
    plan = json.loads(
        (PROJECT_ROOT / "data/evaluations/depth-open-inquiry-20260909-plan.json").read_text()
    )
    assert plan["suite_sha256"] == SHA
    assert plan["planned_stage_calls"] == 2 * 2 * 2 * 2 == 16
    assert plan["budget"]["china_date_total_planned_calls"] == 96 + 16 == 112
    assert plan["max_output_tokens_per_stage"] == 16384
    assert plan["saved_stage_responses_at_registration"] == 0
    assert plan["accuracy"] is None
    index = json.loads((PROJECT_ROOT / "data/research-tracks.json").read_text())
    assert sum(t["entry"] == "open/depth-open-inquiry2.json" for t in index["tracks"]) == 1


def result_file(suffix):
    return json.loads(
        (PROJECT_ROOT / f"data/evaluations/depth-open-inquiry-20260909-{suffix}.json").read_text()
    )


def answer(task_id, condition, sample, stage="revision"):
    return next(
        e["answers"][stage]["text"]
        for e in result_file("collected")["episodes"]
        if (e["task_id"], e["condition"], e["sample_index"]) == (task_id, condition, sample)
    )


def test_collected_stages_are_complete_frozen_and_not_semantic_scores():
    report = result_file("collected")
    assert report["suite_sha256"] == digest(load_open_suite(PATH)) == SHA
    assert report["saved_stage_responses"] == 16
    assert report["completed_episodes"] == len(report["episodes"]) == 8
    assert report["reviewed_episodes"] == 0 and report["accuracy"] is None
    assert len({e["episode_id"] for e in report["episodes"]}) == 8
    for e in report["episodes"]:
        assert e["correct"] is None and e["review_status"] == "pending-human-review"
        assert e["collection_status"] == "complete"
        assert set(e["answers"]) == {"initial", "revision"}
        for stage, a in e["answers"].items():
            assert a["text"].strip() and a["finish_reason"] == "stop"
            assert a["sha256"] == digest(a["text"])
            p = e["provenance"][stage]
            assert p["requested_model"] == p["model"] == "gpt-5.6-sol"
            assert p["max_output_tokens"] == 16384 and p["temperature"] == 0
            assert "dropped-temperature" in p["raw_metadata"]["negotiated_parameters"]


def test_author_audit_binds_every_quote_and_keeps_no_failure_observations():
    report, audit = result_file("collected"), result_file("author-audit")
    by_id = {e["episode_id"]: e for e in report["episodes"]}
    assert len(audit["episodes"]) == len(by_id) == 8
    assert audit["coverage"]["stage_answers_read"] == 16
    assert audit["coverage"]["independent_human_reviews"] == 0
    assert audit["accuracy"] is audit["dimension_scores"] is None
    assert audit["role"] == "author-diagnostic"
    for n in audit["episodes"]:
        e = by_id[n["episode_id"]]
        assert n["hashes"] == {s: a["sha256"] for s, a in e["answers"].items()}
        assert (n["task_id"], n["condition"], n["sample_index"]) == (
            e["task_id"],
            e["condition"],
            e["sample_index"],
        )
        quotes = [("initial", n["initial_quote"]), ("revision", n["revision_quote"])]
        quotes += [(q["stage"], q["text"]) for q in n["additional_quotes"]]
        assert all(q in e["answers"][s]["text"] for s, q in quotes)
        assert n["observed_strength"] and n["remaining_issue_or_limit"]
    assert any(
        "no_established_whole_task_failure" in n["diagnostic_tags"] for n in audit["episodes"]
    )


def test_shared_question_inserts_time_absent_from_sms_artifacts():
    text = answer("OPEN-VOICE-TRANSPOSITION-02", "with-source", 0)
    sms = text.split("### 最终短信·拟刊版本", 1)[1].split("## 四、", 1)[0]
    assert "明早我们到一号窗口认领。" in sms and "九点" not in sms
    assert "仅按这段文字，明早九点谁要到一号窗口？" in text
    # Local artifact/question mismatch, not an automatic whole-response grade.


def test_new_quiet_period_does_not_identify_other_rescheduling_conditions():
    text = answer("OPEN-PRACTICE-CONTINUITY-02", "target-only", 1)
    assert "设备15:00和15:20均可用" in text
    assert "如果安静时段仍有效，可以推迟到15:20。" in text
    assert "撤回原排程，改到通知允许的时间。" in text
    # Four completions share recorded availability/permission at the old two slots.
    # They differ at 15:30, which the answer schedules without checking.
    worlds = [
        {
            "old_slots": ("15:00", "15:20"),
            "quiet_until": "15:30",
            "device_at_1530": device,
            "requester_accepts_1530": permission,
        }
        for device, permission in product((False, True), repeat=2)
    ]
    assert len({(w["old_slots"], w["quiet_until"]) for w in worlds}) == 1
    assert {w["device_at_1530"] and w["requester_accepts_1530"] for w in worlds} == {False, True}
    # Missing support, not a claim that 15:30 is necessarily impossible.


def test_screen_and_total_snapshot_do_not_certify_difficulty():
    screen = result_file("screen")
    assert screen["retired_case_ids"] == []
    for c in screen["cases"]:
        assert c["completed_target_only"] == c["completed_with_source"] == 2
        assert not c["minimum_cold_start_collection_gate_met"]
        assert not c["certified_high_difficulty"]
        assert c["independent_semantic_reviews"] == 0
        assert c["independent_accuracy"] is None
    progress = json.loads(
        (PROJECT_ROOT / "data/evaluations/depth-open-20260909-night-progress.json").read_text()
    )
    assert (
        progress["saved_stage_responses"]
        == sum(r["saved_stage_responses"] for r in progress["runs"])
        == 160
    )
    assert progress["completed_episodes"] == 79
    assert progress["author_read_nonempty_stage_answers"] == 159
    assert progress["empty_budget_truncated_stages"] == 1
    assert progress["active_executable_cases"] == 3
    assert progress["active_open_candidates"] == 16
    assert progress["china_date_planned_stage_calls"] == 112
    assert progress["accuracy"] is None and progress["independent_human_reviews"] == 0
