"""Local construction witnesses, not a semantic grader of concepts or justice.

Small completions below establish only a named ambiguity or feasible action.
They are deliberately not exhaustive models of the humanistic target tasks.
"""

import json
from collections import Counter
from itertools import product

import pytest

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.models.prompt import Condition
from mindsetbench.open_tasks import build_open_prompt, digest, load_open_suite

PATH = PROJECT_ROOT / "data/open/depth-open-reflexive2.json"
PREVIOUS = PROJECT_ROOT / "data/open/depth-open-conceptual2.json"
SUITE_SHA = "8586a1d72b5fbf5da648e709e2a8a20f03719065b85a922d06e8090099a3fe3c"


def test_frozen_sources_and_rubric_with_new_targets():
    suite, old = load_open_suite(PATH), load_open_suite(PREVIOUS)
    assert digest(suite) == SUITE_SHA
    assert digest(old) == "a18bf3017f744539bd3555e17191a41dc2f4d2ee3928b4bb74bf641b12176151"
    assert suite.rubric == old.rubric and len(suite.tasks) == 2
    for new_task, old_task in zip(suite.tasks, old.tasks, strict=True):
        assert new_task.source == old_task.source
        assert new_task.evidence != old_task.evidence
        assert new_task.id != old_task.id
        assert len(new_task.reviewer_calibration.acceptable_directions) >= 3
        assert len(new_task.reviewer_calibration.transfer_limits) >= 3


@pytest.mark.parametrize("condition", [Condition.TARGET_ONLY, Condition.WITH_SOURCE])
def test_sealed_evidence_and_calibration_never_leak_into_initial(condition):
    suite = load_open_suite(PATH)
    for task in suite.tasks:
        initial = build_open_prompt(suite, task, condition, "initial")
        revision = build_open_prompt(suite, task, condition, "revision", "原草案保留原话。")
        assert (task.source.solution in initial.user) == (condition == Condition.WITH_SOURCE)
        for item in task.revision_evidence:
            assert item.text not in initial.user and f"[{item.id}]" not in initial.user
            assert item.text in revision.user
        for notes in task.reviewer_calibration.model_dump().values():
            assert all(note not in p.user for note in notes for p in (initial, revision))
        assert all(task.mindset not in p.user for p in (initial, revision))


def test_research_index_has_unique_ids_and_exactly_covers_open_suite_files():
    index = json.loads((PROJECT_ROOT / "data/research-tracks.json").read_text())
    tracks = index["tracks"]
    assert len({t["id"] for t in tracks}) == len(tracks)
    entries = [PROJECT_ROOT / "data" / t["entry"] for t in tracks if t["entry"].startswith("open/")]
    files = {
        p for p in (PROJECT_ROOT / "data/open").iterdir() if p.suffix in {".json", ".yaml"}
    }
    assert len(entries) == len(set(entries)) and set(entries) == files
    counts = Counter(task.id for path in entries for task in load_open_suite(path).tasks)
    assert counts and all(count == 1 for count in counts.values())


def test_n7_one_person_declining_does_not_identify_another_persons_cost():
    # Identical recorded refusal with no immediate effect, different future cost to author.
    observed = ("other_member", "declined", "meeting_continued")
    completions = [(observed, author_cost) for author_cost in (False, True)]
    assert len({record for record, _ in completions}) == 1
    assert {cost for _, cost in completions} == {False, True}
    text = load_open_suite(PATH).tasks[0].revision_evidence[0].text
    assert "另一成员" in text and "没有记录其后机会" in text


def test_n3_performance_statement_does_not_settle_contract_or_cleanup_consent():
    # N3 records paid performance and explicitly rejects the extra cleanup inference.
    completions = [
        {"performed": True, "cleanup_inferred": False, "contract_voluntary": v}
        for v in (False, True)
    ]
    assert len({(w["performed"], w["cleanup_inferred"]) for w in completions}) == 1
    assert {w["contract_voluntary"] for w in completions} == {False, True}
    text = load_open_suite(PATH).tasks[0].evidence[2].text
    assert "只谈散场" in text and "是否自愿接受演出合同" in text


def test_n10_concept_exposure_and_question_change_have_indistinguishable_observed_cells():
    # Two countermodels of a hypothetical binary response, not invented survey counts.
    def by_concept(exposed, changed_question):
        return exposed

    def by_question(exposed, changed_question):
        return changed_question

    assert all(by_concept(x, x) == by_question(x, x) for x in (False, True))
    assert by_concept(True, False) != by_question(True, False)
    text = load_open_suite(PATH).tasks[0].revision_evidence[-1].text
    assert "前后问法不同" in text and "没有未见解释的同期组" in text


def test_r2_splitting_an_organization_does_not_duplicate_people():
    # Two possible normative allocations: individual claims versus equal present groups.
    # Neither is the target gold. The example makes their consequences explicit.
    original = {"old": {"a", "b", "c", "d", "e", "f"}}
    split = {"甲": {"a", "b", "c"}, "乙": {"d", "e"}, "丁": {"f"}}
    assert set.union(*original.values()) == set.union(*split.values())
    assert sum(map(len, split.values())) == 6
    individual = {name: 1 for people in split.values() for name in people}
    equal_groups = {
        name: 6 / len(split) / len(people) for people in split.values() for name in people
    }
    assert sum(individual.values()) == pytest.approx(sum(equal_groups.values())) == 6
    assert individual["f"] != equal_groups["f"]
    text = load_open_suite(PATH).tasks[1].evidence[1].text
    assert "没有关于分组后谁继受全部权利的共同协议" in text


def test_r4_assisted_product_is_compatible_with_different_independent_capabilities():
    worlds = [
        dict(assisted_product=True, can_prepare=p, can_teach=t)
        for p, t in product((False, True), repeat=2)
    ]
    assert all(w["assisted_product"] for w in worlds)
    assert any(w["can_prepare"] and w["can_teach"] for w in worlds)
    assert any(not w["can_prepare"] and not w["can_teach"] for w in worlds)
    text = load_open_suite(PATH).tasks[1].evidence[3].text
    assert "在馆员指示下" in text and "没有二人独立备料或教新人的记录" in text


def test_r5_one_mold_feasible_custody_and_partial_performance_without_collective_release():
    # Witness a lawful partial action, not a recommended or morally optimal settlement.
    possible_custody = ({"museum"}, {"甲"}, {"乙"}, {"joint_custodian"})
    assert all(len(holders) == 1 for holders in possible_custody)
    assert {"甲", "乙"} not in possible_custody  # not two exclusive physical copies
    authorized_actions = {"stop_own_course", "edit_own_manual", "transfer_escrow", "hold_mold"}
    witness_actions = {"stop_own_course", "edit_own_manual", "hold_mold"}
    assert witness_actions <= authorized_actions
    assert "waive_all_claims" not in authorized_actions
    text = load_open_suite(PATH).tasks[1].evidence[4].text
    assert "物理上只有一套复制模" in text and "可继续封存" in text
    assert "替丁放弃请求" in text


def test_r7_individual_knowledge_does_not_establish_group_knowledge():
    worlds = [
        {"contact_knows": True, "other_a_knows": a, "other_b_knows": b}
        for a, b in product((False, True), repeat=2)
    ]
    assert all(w["contact_knows"] for w in worlds)
    assert any(not w["other_a_knows"] for w in worlds)
    assert any(w["other_a_knows"] for w in worlds)
    text = load_open_suite(PATH).tasks[1].revision_evidence[0].text
    assert "没有被授权改变不可复制条款" in text and "不改变其R1违约事实" in text


def test_r10_receipt_publicity_and_release_are_distinct_permissions():
    permissions = {"unconditional_receipt": True, "publicity": False, "release": False}
    assert permissions["unconditional_receipt"]
    assert not any(permissions[key] for key in ("publicity", "release"))
    text = load_open_suite(PATH).tasks[1].revision_evidence[-1].text
    assert "不附带公开致谢和终结承诺的款项" in text and "无人获全体终结授权" in text


def test_both_waves_have_nonshrinking_feasible_resources():
    for task in load_open_suite(PATH).tasks:
        assert "6工作人员小时" in task.evidence[-1].text
        assert "第二轮另有6工作人员小时" in task.revision_evidence[-1].text
        assert "60分钟" in task.evidence[-1].text
        assert "60分钟" in task.revision_evidence[-1].text
    # One staff member: preparation, one-hour meeting, synthesis/publication.
    assert sum((120, 60, 180)) == 6 * 60
    # Two members attending: each meeting hour charged, still within budget.
    assert sum((90, 2 * 60, 150)) == 6 * 60


def test_reflexive_plan_is_frozen_and_does_not_claim_collection():
    plan = json.loads(
        (PROJECT_ROOT / "data/evaluations/depth-open-reflexive-20260909-plan.json").read_text()
    )
    suite = load_open_suite(PATH)
    assert plan["suite_sha256"] == digest(suite) == SUITE_SHA
    assert plan["status"] == "preregistered-queued-provider-pause"
    assert plan["conditions"] == ["target-only", "with-source"]
    assert plan["model"] == "gpt-5.6-sol"
    assert plan["max_output_tokens_per_stage"] == 16384
    assert plan["planned_stage_calls"] == len(suite.tasks) * 2 * plan["samples_per_item"] * 2 == 16
    assert plan["saved_stage_responses_at_registration"] == 0
    assert plan["accuracy"] is None
    assert plan["budget"]["china_date_total_planned_calls"] == 56
    assert plan["budget"]["round_new_planned_stage_calls"] <= 40
    assert plan["budget"]["china_date_total_planned_calls"] <= 160


def test_reflexive_complete_audit_is_bound_to_all_frozen_answers():
    root = PROJECT_ROOT / "data/evaluations"
    raw = json.loads((root / "depth-open-reflexive-20260909-collected.json").read_text())
    audit = json.loads((root / "depth-open-reflexive-20260909-author-audit.json").read_text())
    assert raw["suite_sha256"] == audit["suite_sha256"] == SUITE_SHA
    assert raw["completed_episodes"] == 8 and raw["saved_stage_responses"] == 16
    assert raw["remaining_planned_stage_responses"] == 0
    assert raw["accuracy"] is None and audit["dimension_scores"] is None
    assert raw["reviewed_episodes"] == audit["coverage"]["independent_human_reviews"] == 0
    assert audit["role"] == "author-diagnostic"
    episodes = {e["episode_id"]: e for e in raw["episodes"]}
    assert {e["episode_id"] for e in audit["episodes"]} == set(episodes)
    for note in audit["episodes"]:
        episode = episodes[note["episode_id"]]
        assert episode["correct"] is None and episode["collection_status"] == "complete"
        for stage in ("initial", "revision"):
            answer = episode["answers"][stage]
            assert answer["text"].strip() and answer["finish_reason"] == "stop"
            assert note["hashes"][stage] == answer["sha256"] == digest(answer["text"])
            assert note[f"{stage}_quote"] in answer["text"]
        for quote in note.get("additional_quotes", []):
            assert quote["text"] in episode["answers"][quote["stage"]]["text"]


def test_custody_nonclaim_does_not_entail_revenue_consent_in_the_authored_example():
    # A countermodel to the answer's permission inference, not a unique justice theory.
    worlds = [
        dict(five_approve_revenue=True, sixth_nonclaims_custody=True, sixth_approves_revenue=v)
        for v in (False, True)
    ]
    assert len({(w["five_approve_revenue"], w["sixth_nonclaims_custody"]) for w in worlds}) == 1
    assert {w["sixth_approves_revenue"] for w in worlds} == {False, True}
    assert not all(w["five_approve_revenue"] and w["sixth_approves_revenue"] for w in worlds)


def test_revised_member_example_adds_a_payment_premise_not_in_its_original():
    raw = json.loads(
        (PROJECT_ROOT / "data/evaluations/depth-open-reflexive-20260909-collected.json").read_text()
    )
    episode = next(e for e in raw["episodes"] if e["episode_id"] == "aafdaf4ed9b6e25e12281855")
    original = episode["answers"]["initial"]["text"].split("## 六、结构变化检验与反例", 1)[1]
    revised = episode["answers"]["revision"]["text"].split("### 对原成员变化例子的重做", 1)[1]
    revised = revised.split("# 四、", 1)[0]
    assert "丁另行声明不主张保管但保留姓名拒绝权" in original
    assert "转出结余" in original and "按指定金额收款" not in original
    assert "丁书面表示不主张保管、拒绝宣传署名但可按指定金额收款" in revised
    assert "分别记录其备料、使用复制模及教新人的过程" in episode["answers"]["initial"]["text"]


def test_missing_desired_outcome_is_not_by_itself_a_counterexample_to_a_limited_guarantee():
    # An illustrative commitment set. A real reviewer must extract the answer's own set.
    retained_guarantees = {"stopped_use", "offered_voluntary_trial", "no_invented_authority"}
    completed = {"stopped_use", "offered_voluntary_trial", "no_invented_authority"}
    desired_outcome = "independent_teaching"
    assert desired_outcome not in completed
    assert retained_guarantees <= completed
    assert not (retained_guarantees - completed)
    # If the answer retains the outcome as a guarantee, the same process would refute it.
    assert (retained_guarantees | {desired_outcome}) - completed == {desired_outcome}
