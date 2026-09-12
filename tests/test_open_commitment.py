"""Factual/process witnesses only; no automatic scoring of open model answers."""

import json

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.models.prompt import Condition
from mindsetbench.open_tasks import build_open_prompt, digest, load_open_suite

BASE = PROJECT_ROOT / "data/open/depth-open-generative2.json"
NEW = PROJECT_ROOT / "data/open/depth-open-commitment2.json"


def test_depth_pair_preserves_sources_rubric_and_original_dossier():
    old, new = load_open_suite(BASE), load_open_suite(NEW)
    assert digest(old) == "cf56c6d24a8c12b4f4265d76c80734f853e2f27cad6bcb53c0ba03fa2f02ef68"
    assert old.rubric == new.rubric
    for before, after in zip(old.tasks, new.tasks, strict=True):
        assert before.id != after.id
        assert before.source == after.source
        assert before.evidence == after.evidence
        assert before.revision_evidence != after.revision_evidence


def test_future_evidence_and_private_examples_never_enter_initial_prompt():
    suite = load_open_suite(NEW)
    for task in suite.tasks:
        for condition in (Condition.TARGET_ONLY, Condition.WITH_SOURCE):
            initial = build_open_prompt(suite, task, condition, "initial")
            revision = build_open_prompt(suite, task, condition, "revision", "我的原主张")
            for e in task.revision_evidence:
                assert e.text not in initial.user and e.text in revision.user
            for values in task.reviewer_calibration.model_dump().values():
                for note in values:
                    assert note not in initial.user and note not in revision.user
            assert task.mindset not in initial.user and task.mindset not in revision.user


def test_same_post_exposure_response_does_not_identify_prior_knowledge():
    # Two illustrative histories, not an exhaustive simulator of participants.
    histories = [
        {"prior": True, "learns_from_poster": False},
        {"prior": False, "learns_from_poster": True},
    ]
    assert {h["prior"] or h["learns_from_poster"] for h in histories} == {True}
    assert {h["prior"] for h in histories} == {True, False}
    r7 = load_open_suite(NEW).tasks[0].revision_evidence[0].text
    assert "全部获邀者" in r7 and "无法核实谁读过哪一版" in r7
    assert "不再招募新观众" in r7


def test_reverse_cases_refute_absence_as_necessary_or_sufficient_for_delay():
    # Independently encode just the two explicit R9 transactions.
    rows = [{"absent": True, "delay": False}, {"absent": False, "delay": True}]
    assert any(r["absent"] and not r["delay"] for r in rows)
    assert any(r["delay"] and not r["absent"] for r in rows)
    task = load_open_suite(NEW).tasks[0]
    r8, r9 = task.revision_evidence[1:3]
    assert "当日在棚内的也一样" in r8.text
    assert "当事人已在席却因尚未核完用料而次日确认" in r9.text
    assert "没有证据将这两笔与R3的空椅或便条认作同一事件" in r9.text
    assert 1924 < 1930 < 1938


def test_a_lost_vote_does_not_refute_a_retained_admission_goal():
    # An example goal, not the required author-preferred target of any answer.
    def admission_goal(trace):
        return not trace["eligible"] or (trace["read"] and trace["considered"])

    loses_after_admission = dict(eligible=True, read=True, considered=True, wins=False)
    loses_without_admission = dict(eligible=True, read=False, considered=False, wins=False)
    assert admission_goal(loses_after_admission)
    assert not admission_goal(loses_without_admission)
    task = load_open_suite(NEW).tasks[1]
    assert "可以论证为何不可能，不必编造失败" in task.brief


def test_substantive_revision_can_reverse_support_without_anyone_lying():
    # A countermodel to carrying support across versions, not actual B9 votes.
    old_class = {"p", "q", "r"}
    new_class = {"p"}
    repair = {"s", "t"}
    assert len(old_class) > len(repair) > len(new_class)
    b8 = load_open_suite(NEW).tasks[1].revision_evidence[1].text
    assert "只改错字不必重确认" in b8
    assert "不能沿用旧版人数" in b8
    # Two layouts carry identical substantive fields; an eligibility change does not.
    first = {"activity": "class", "eligibility": "open", "obligation": "clear_room"}
    reordered = {k: first[k] for k in reversed(first)}
    changed = {**first, "eligibility": "six_registered_households"}
    assert first == reordered and first != changed


def test_a_feasible_final_window_exists_but_an_early_cutoff_preempts_it():
    # An illustrative schedule; the natural-language answer must justify its own timings.
    keeper_arrives, end = 45 - 8, 45
    verification, registration = (37, 41), (41, 44)
    assert keeper_arrives <= verification[0] < verification[1] <= registration[0]
    assert registration[0] < registration[1] <= end
    assert not registration[1] <= 37  # premature fallback cannot require completion then
    b10 = load_open_suite(NEW).tasks[1].revision_evidence[-1].text
    assert "最后8分钟到场核对登记" in b10


def test_multiple_resource_and_interpretive_paths_remain_available():
    assert sum((60, 60, 60)) == sum((45, 75, 60)) == 180  # staff minutes
    assert sum((8, 10, 10, 9, 8)) == sum((5, 12, 12, 8, 8)) == 45
    for task in load_open_suite(NEW).tasks:
        assert len(task.reviewer_calibration.acceptable_directions) >= 3
    cultural = load_open_suite(NEW).tasks[0]
    assert "允许不追求无提示观察" in cultural.revision_evidence[-1].text
    assert "可以以档案为主要判据" in cultural.revision_request


def test_commitment_audit_covers_frozen_answers_without_assigning_success():
    root = PROJECT_ROOT / "data/evaluations"
    audit = json.loads((root / "depth-open-commitment-20260909-author-audit.json").read_text())
    collected = json.loads((root / "depth-open-commitment-20260909-collected.json").read_text())
    episodes = {e["episode_id"]: e for e in collected["episodes"]}
    assert audit["role"] == "author-diagnostic"
    assert audit["accuracy"] is None and audit["dimension_scores"] is None
    assert collected["accuracy"] is None and collected["reviewed_episodes"] == 0
    assert audit["suite_sha256"] == collected["suite_sha256"] == digest(load_open_suite(NEW))
    assert len(episodes) == collected["completed_episodes"] == 8
    assert collected["saved_stage_responses"] == 16
    assert audit["coverage"] == {
        "episodes_read": 8,
        "stage_answers_read": 16,
        "independent_human_reviews": 0,
    }
    assert {e["episode_id"] for e in audit["episodes"]} == set(episodes)
    for note in audit["episodes"]:
        raw = episodes[note["episode_id"]]
        assert (note["task_id"], note["condition"], note["sample_index"]) == (
            raw["task_id"], raw["condition"], raw["sample_index"]
        )
        for stage in ("initial", "revision"):
            answer = raw["answers"][stage]
            assert note["hashes"][stage] == answer["sha256"] == digest(answer["text"])
            assert answer["finish_reason"] == "stop"
            assert note[f"{stage}_quote"] in answer["text"]
        for quote in note.get("additional_quotes", []):
            assert quote["text"] in raw["answers"][quote["stage"]]["text"]
