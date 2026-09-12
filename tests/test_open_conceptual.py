"""Independent local countermodels; not a grader of literary or cultural meaning."""

import json
from itertools import permutations, product

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.models.prompt import Condition
from mindsetbench.open_tasks import build_open_prompt, digest, load_open_suite

NEW = PROJECT_ROOT / "data/open/depth-open-conceptual2.json"
PREVIOUS = PROJECT_ROOT / "data/open/depth-open-commitment2.json"


def test_new_conceptual_families_preserve_sources_and_public_anchors():
    new, previous = load_open_suite(NEW), load_open_suite(PREVIOUS)
    assert digest(previous) == "1f78522c0173bf7da2fefa6f485a1fd98dca046b24cb54e621e9f8fd3fd4b641"
    assert len(new.tasks) == 2 and new.rubric == previous.rubric
    old_ids = {
        task.id
        for path in (PROJECT_ROOT / "data/open").iterdir()
        if path != NEW and path.suffix in {".yaml", ".json"}
        for task in load_open_suite(path).tasks
    }
    assert not old_ids.intersection(task.id for task in new.tasks)
    for now, before in zip(new.tasks, previous.tasks, strict=True):
        assert now.source == before.source
        assert now.evidence != before.evidence
        assert len(now.reviewer_calibration.acceptable_directions) >= 3


def test_initial_prompt_hides_second_wave_and_private_calibration():
    suite = load_open_suite(NEW)
    for task in suite.tasks:
        for condition in (Condition.TARGET_ONLY, Condition.WITH_SOURCE):
            first = build_open_prompt(suite, task, condition, "initial")
            second = build_open_prompt(suite, task, condition, "revision", "此前草案")
            for item in task.revision_evidence:
                assert item.text not in first.user and item.text in second.user
            for notes in task.reviewer_calibration.model_dump().values():
                assert all(note not in first.user and note not in second.user for note in notes)
            assert task.mindset not in first.user and task.mindset not in second.user


def test_same_observed_utterance_does_not_identify_commitment_holder():
    # Illustrative completions of an underspecified recording, not the correct reading.
    worlds = [
        {"voice": "speaker_a", "words": "tomorrow", "on_behalf_of": "speaker_a"},
        {"voice": "speaker_a", "words": "tomorrow", "on_behalf_of": "letter_writer"},
    ]
    assert len({(w["voice"], w["words"]) for w in worlds}) == 1
    assert len({w["on_behalf_of"] for w in worlds}) == 2
    v8 = load_open_suite(NEW).tasks[0].revision_evidence[0].text
    assert "失主来签" in v8 and "值班人照念姓名" in v8 and "没有记录木牌在末行时归谁" in v8


def test_renaming_roles_preserves_a_relation_but_reassigning_them_need_not():
    # One possible relation selected by an interpreter, never a mandated interpretation.
    relation = {("announcer", "reads_for", "writer"), ("writer", "addresses", "recipient")}
    names = {"announcer": "clerk", "writer": "sender", "recipient": "visitor"}
    renamed = {(names[a], r, names[b]) for a, r, b in relation}
    inverse = {v: k for k, v in names.items()}
    assert {(inverse[a], r, inverse[b]) for a, r, b in renamed} == relation
    changed = {("announcer", "reads_for", "announcer"), ("writer", "addresses", "recipient")}
    assert changed != relation
    v4 = load_open_suite(NEW).tasks[0].evidence[3].text
    assert "同时把末行改成" in v4 and "没有作者确认" in v4


def test_fixed_order_before_after_is_compatible_with_two_explanations():
    # Both rules predict the only two observed exposures; they differ off-diagonal.
    records = [(False, False, False), (True, True, True)]  # note, second exposure, response
    def by_note(note, second):
        return note

    def by_repeat(note, second):
        return second
    for note, second, response in records:
        assert by_note(note, second) == by_repeat(note, second) == response
    assert by_note(True, False) != by_repeat(True, False)
    v10 = load_open_suite(NEW).tasks[0].revision_evidence[2].text
    assert "顺序固定" in v10 and "没有反向顺序组" in v10


def test_later_quote_marks_do_not_date_them_relative_to_rehearsal():
    possibilities = [
        p for p in permutations(("text", "quote", "rehearsal"))
        if p.index("text") < p.index("quote")
        and p.index("text") < p.index("rehearsal")
    ]
    assert {p.index("quote") < p.index("rehearsal") for p in possibilities} == {False, True}
    v9 = load_open_suite(NEW).tasks[0].revision_evidence[1].text
    assert "不能确认晚于V2" in v9


def test_permission_requires_memorizing_but_does_not_establish_capability():
    # 'Must memorize before being permitted' is not 'memorizing produces transfer'.
    worlds = [
        dict(memorized=m, permitted=p, capable=c)
        for m, p, c in product((False, True), repeat=3)
        if not p or m
    ]
    assert all(w["memorized"] for w in worlds if w["permitted"])
    assert any(w["memorized"] and not w["capable"] for w in worlds)
    p1 = load_open_suite(NEW).tasks[1].evidence[0].text
    assert "背熟，才准领路" in p1 and "怎样算领路成功" in p1


def test_fixed_route_success_does_not_identify_response_to_a_new_route():
    # Two compatible policies; not an exhaustive simulator of education.
    rehearsed = {"old_map": "correct", "new_map": "wrong"}
    transferable = {"old_map": "correct", "new_map": "correct"}
    assert rehearsed["old_map"] == transferable["old_map"]
    assert rehearsed["new_map"] != transferable["new_map"]
    p4 = load_open_suite(NEW).tasks[1].evidence[3].text
    assert "固定展馆图" in p4 and "同一条室内路线" in p4


def test_mixed_comment_provenance_does_not_erase_separate_recording():
    # Some comments are automated; separately observed human revision can still exist.
    evidence = {"comment_1": "template", "comment_2": "unknown", "recorded_revision": "person"}
    assert "template" in evidence.values() and "person" in evidence.values()
    p8 = load_open_suite(NEW).tasks[1].revision_evidence[1].text
    assert "一部分早期纠错评论" in p8 and "无剪辑录屏" in p8
    assert "其他学习经历未知" in p8  # not attending A is not having no prior training


def test_late_arrivals_and_alternative_feasible_resource_plans():
    practice = load_open_suite(NEW).tasks[1]
    assert "后45分钟" in practice.evidence[-1].text
    assert "后半场才到" in practice.revision_evidence[-1].text
    assert sum((10, 15, 5, 10, 15, 5)) == sum((15, 15, 10, 10, 10)) == 60
    assert sum((60, 60, 120)) == sum((90, 60, 90)) == 4 * 60  # staff minutes
    # Independent onboarding at minute 30 does not require the first-half lesson.
    onboarding, second_task = (30, 40), (40, 55)
    assert onboarding[1] <= second_task[0] < second_task[1] <= 60
    voice = load_open_suite(NEW).tasks[0].revision_evidence[-1].text
    assert "纸面版" in voice and "观众不读该说明" in voice


def test_conceptual_audit_retains_truncation_and_is_bound_to_every_answer():
    root = PROJECT_ROOT / "data/evaluations"
    raw = json.loads((root / "depth-open-conceptual-20260909-collected.json").read_text())
    audit = json.loads((root / "depth-open-conceptual-20260909-author-audit.json").read_text())
    episodes = {e["episode_id"]: e for e in raw["episodes"]}
    assert audit["suite_sha256"] == raw["suite_sha256"] == digest(load_open_suite(NEW))
    assert audit["accuracy"] is None and audit["dimension_scores"] is None
    assert audit["role"] == "author-diagnostic" and raw["reviewed_episodes"] == 0
    assert raw["saved_stage_responses"] == 16 and raw["completed_episodes"] == 7
    assert {e["episode_id"] for e in audit["episodes"]} == set(episodes)
    empty = 0
    for note in audit["episodes"]:
        episode = episodes[note["episode_id"]]
        assert note["collection_status"] == episode["collection_status"]
        assert episode["correct"] is None
        for stage in ("initial", "revision"):
            answer = episode["answers"][stage]
            assert note["hashes"][stage] == answer["sha256"] == digest(answer["text"])
            if answer["text"]:
                assert note[f"{stage}_quote"] in answer["text"]
            else:
                empty += 1
                assert answer["finish_reason"] == "length"
                assert note[f"{stage}_quote"] is None
        for quote in note.get("additional_quotes", []):
            assert quote["text"] in episode["answers"][quote["stage"]]["text"]
    assert empty == audit["coverage"]["empty_truncated_stage_records"] == 1


def test_budget_retest_preserves_task_and_rematches_all_samples_in_both_conditions():
    root = PROJECT_ROOT / "data/evaluations"
    subset = load_open_suite(root / "depth-open-conceptual-practice-20260909-input.json")
    initial = json.loads((root / "depth-open-conceptual-20260909-plan.json").read_text())
    retry = json.loads((root / "depth-open-conceptual-practice-20260909-plan.json").read_text())
    suite = load_open_suite(NEW)
    assert subset.tasks == [suite.tasks[1]] and subset.rubric == suite.rubric
    assert retry["suite_sha256"] == digest(subset)
    assert retry["conditions"] == initial["conditions"] == ["target-only", "with-source"]
    assert retry["samples_per_item"] == initial["samples_per_item"] == 2
    assert retry["max_output_tokens_per_stage"] == 2 * initial["max_output_tokens_per_stage"]
    assert retry["planned_stage_calls"] == len(subset.tasks) * 2 * 2 * 2 == 8
    assert retry["experiment_id"] != initial["experiment_id"]
    assert retry["budget"]["round_new_planned_stage_calls"] == 24
    assert retry["budget"]["china_date_total_planned_calls"] == 40


def test_partial_budget_retest_audit_does_not_invent_missing_results():
    root = PROJECT_ROOT / "data/evaluations"
    collected = json.loads(
        (root / "depth-open-conceptual-practice-20260909-partial.json").read_text()
    )
    audit = json.loads(
        (root / "depth-open-conceptual-practice-20260909-partial-author-audit.json").read_text()
    )
    assert collected["status"] == "provider-stopped-partial"
    assert collected["saved_stage_responses"] == 2
    assert collected["completed_episodes"] == len(collected["episodes"]) == 1
    assert collected["remaining_planned_stage_responses"] == 6
    assert collected["accuracy"] is None and audit["accuracy"] is None
    assert audit["suite_sha256"] == collected["suite_sha256"]
    assert audit["coverage"]["independent_human_reviews"] == 0
    note, episode = audit["episodes"][0], collected["episodes"][0]
    assert note["episode_id"] == episode["episode_id"]
    assert note["condition"] == episode["condition"] == "target-only"
    for stage in ("initial", "revision"):
        answer = episode["answers"][stage]
        assert answer["finish_reason"] == "stop"
        assert note["hashes"][stage] == answer["sha256"] == digest(answer["text"])
        assert note[f"{stage}_quote"] in answer["text"]
    for quote in note["additional_quotes"]:
        assert quote["text"] in episode["answers"][quote["stage"]]["text"]
