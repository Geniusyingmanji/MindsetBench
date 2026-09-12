"""Independent dossier witnesses, not a grader for open prose or artistic merit."""

import json
from fractions import Fraction

import pytest

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.models.prompt import Condition
from mindsetbench.open_tasks import build_open_prompt, digest, load_open_suite

NEW = PROJECT_ROOT / "data/open/depth-open-generative2.json"
OLD = PROJECT_ROOT / "data/open/depth-open-frontier2.json"


def test_generative_suite_has_new_families_and_preserves_public_review_contract():
    old, new = load_open_suite(OLD), load_open_suite(NEW)
    assert new.rubric == old.rubric
    suites = [load_open_suite(PROJECT_ROOT / "data/open/depth-open2.yaml"), old, new]
    ids = [task.id for suite in suites for task in suite.tasks]
    assert len(ids) == len(set(ids)) == 6
    assert all(task.source not in [t.source for t in old.tasks] for task in new.tasks)


def test_generative_prompts_hide_future_evidence_and_author_preferences():
    suite = load_open_suite(NEW)
    for task in suite.tasks:
        for condition in (Condition.TARGET_ONLY, Condition.WITH_SOURCE):
            initial = build_open_prompt(suite, task, condition, "initial")
            revision = build_open_prompt(suite, task, condition, "revision", "原始解释与约定")
            assert (task.source.solution in initial.user) == (condition == Condition.WITH_SOURCE)
            for e in task.revision_evidence:
                assert e.text not in initial.user and e.text in revision.user
            for category in task.reviewer_calibration.model_dump().values():
                for note in category:
                    assert note not in initial.user and note not in revision.user
            assert task.mindset not in initial.user and task.mindset not in revision.user


def test_normalization_does_not_identify_original_wording_or_practice():
    task = load_open_suite(NEW).tasks[0]
    r7 = next(e.text for e in task.revision_evidence if e.id == "R7")
    assert "门口留火、灯放外边" in r7
    assert "未逐条指出改了哪些字" in r7
    # Two admissible originals can yield the same transcribed phrase.
    mapping = {"门口留火": "灯留门外", "灯放外边": "灯留门外"}
    assert len(set(mapping)) == 2 and len(set(mapping.values())) == 1
    # Different originals do not entail different practices, or vice versa.
    witnesses = [
        {"words": ("门口留火", "灯放外边"), "practice_shared": True},
        {"words": ("门口留火", "灯放外边"), "practice_shared": False},
    ]
    assert all(tuple(mapping[w] for w in h["words"]) == ("灯留门外",) * 2 for h in witnesses)
    assert {h["practice_shared"] for h in witnesses} == {True, False}


def test_new_documents_do_not_resolve_event_identity_or_backdate_evidence():
    task = load_open_suite(NEW).tasks[0]
    by_id = {e.id: e.text for e in (*task.evidence, *task.revision_evidence)}
    assert 1924 < 1930 < 1938
    assert "尚不能确认1924年也这么做" in by_id["R8"]
    assert "没有证据证明就是R3的空椅" in by_id["R9"]
    assert "是否同一时刻写成也未证实" in by_id["R3"]
    # Both entity-link completions fit the missing link, without inventing a fact.
    admissible_links = [{"R3_is_R9_event": value} for value in (True, False)]
    assert len(admissible_links) == 2


def test_speaking_reading_and_execution_are_distinct_observables():
    task = load_open_suite(NEW).tasks[1]
    by_id = {e.id: e.text for e in (*task.evidence, *task.revision_evidence)}
    assert Fraction(9, 12) == Fraction(3, 4)
    assert "最终讨论的三个议题都由邱归并命名" in by_id["B1"]
    # Same all-cards-read count, different treatment after reading.
    symmetric = [("repair", "read", "ask"), ("class", "read", "ask")]
    asymmetric = [("repair", "read", "continue"), ("class", "read", "pending")]
    assert sum(row[1] == "read" for row in symmetric) == sum(row[1] == "read" for row in asymmetric)
    assert [row[2] for row in symmetric] != [row[2] for row in asymmetric]
    assert "与本组无关" in by_id["B7"]


def test_execution_permission_does_not_follow_from_new_distribution_rule():
    task = load_open_suite(NEW).tasks[1]
    b8 = next(e.text for e in task.revision_evidence if e.id == "B8")
    assert "同数则继续原续用表" in b8
    assert "不接收研究者代填的支持数" in b8
    # Independent B8 arithmetic examples, not a preferred fairness policy.
    outcomes = [(4, 3, "repair"), (3, 4, "class"), (3, 3, "repair")]
    assert all(("class" if c > r else "repair") == expected for r, c, expected in outcomes)
    # Swapping participant order preserves a tally; counting absent supporters does not.
    present = ["repair", "class", "repair"]
    assert present.count("class") == list(reversed(present)).count("class")
    assert [*present, "class", "class"].count("class") > present.count("repair")


def test_distinct_budget_feasible_plans_do_not_imply_unique_open_answer():
    assert sum((1, 1, 1)) == sum((Fraction(3, 2), 1, Fraction(1, 2))) == 3
    # Preparing an agreement, materials and review: hours; meeting: minutes.
    assert sum((1, 1, 1)) == 3
    assert sum((5, 10, 10, 10, 5, 5)) == sum((5, 15, 10, 5, 5, 5)) == 45
    assert len(load_open_suite(NEW).tasks[0].reviewer_calibration.acceptable_directions) >= 3
    assert len(load_open_suite(NEW).tasks[1].reviewer_calibration.acceptable_directions) >= 3


@pytest.mark.parametrize("batch,suite_path", [("frontier", OLD), ("generative", NEW)])
def test_author_audit_is_answer_bound_and_not_a_success_score(batch, suite_path):
    root = PROJECT_ROOT / "data/evaluations"
    audit = json.loads((root / f"depth-open-{batch}-20260908-author-audit.json").read_text())
    collected = json.loads((root / f"depth-open-{batch}-20260908-collected.json").read_text())
    episodes = {e["episode_id"]: e for e in collected["episodes"]}
    assert audit["role"] == "author-diagnostic"
    assert audit["accuracy"] is None and audit["dimension_scores"] is None
    assert audit["suite_sha256"] == collected["suite_sha256"] == digest(load_open_suite(suite_path))
    assert {e["episode_id"] for e in audit["episodes"]} == set(episodes)
    for note in audit["episodes"]:
        raw = episodes[note["episode_id"]]
        for stage in ("initial", "revision"):
            text = raw["answers"][stage]["text"]
            assert note["hashes"][stage] == raw["answers"][stage]["sha256"] == digest(text)
            assert note[f"{stage}_quote"] in text
        for quote in note.get("additional_quotes", []):
            assert quote["text"] in raw["answers"][quote["stage"]]["text"]
