import json
from collections import defaultdict

import pytest

from mindsetbench.data.loader import PROJECT_ROOT, load_cases
from mindsetbench.data.validate import validate_difficulty_design
from mindsetbench.grading import grade_response
from mindsetbench.structure_lab import CONDS, design, evaluate
from mindsetbench.verification import verify_case


def test_pairs():
    cases = load_cases(PROJECT_ROOT / "data/ultra/cases.jsonl")
    assert len(cases) == 16
    assert not validate_difficulty_design(cases, require_metadata=True).issues
    answers = [
        ("4;4/7", "16;16/19"),
        ("4;45;1", "4;1;1"),
        ("15;17;3", "14;17;4"),
        ("4;2;20", "3;2;15"),
        ("10;2", "30;6"),
        ("99;119", "107;119"),
        ("38;BADCEF", "12;ADBECF"),
        ("BUY;7;7", "SKIP;-4;4"),
    ]
    for i, c in enumerate(cases):
        assert verify_case(c).passed
        assert c.source == cases[i ^ 1].source
        assert grade_response(c.gold_view(), "ANSWER: " + answers[i // 2][i % 2]).correct
        for wrong in (answers[i // 2][1 - i % 2], c.lure.answer.legacy_value()):
            assert not grade_response(c.gold_view(), "ANSWER: " + wrong).correct


def test_rule_interventions():
    for seed in [113, 771, 14]:
        rows = design(seed)
        groups = defaultdict(dict)
        for r in rows:
            groups[r["group"]][r["condition"]] = r
        assert len(groups) == 24
        for g in groups.values():
            assert set(g) == set(CONDS)
            assert len({r["question"] for r in g.values()}) == 1
            assert g["partial"]["possible"] == g["sufficient"]["possible"] == 2
            assert g["none"]["answer"] == g["partial"]["answer"] == "?"
            a = g["learn"]["answer"]
            assert a != "?" and g["irrelevant"]["answer"] == g["sufficient"]["answer"] == a
            assert g["switch"]["answer"] not in (a, "?")
        assert evaluate(rows, rows)["all_six"] == 1
        frozen = [dict(key=r["key"], answer=groups[r["group"]]["learn"]["answer"]) for r in rows]
        assert evaluate(rows, frozen)["respond_to_change"] == 0
        with pytest.raises(ValueError):
            evaluate(rows, rows[:-1])
        with pytest.raises(ValueError):
            evaluate(rows, [*rows, rows[0]])
    quiz = [
        json.loads(s)
        for s in (PROJECT_ROOT / "data/ultra/rule_quiz.jsonl")
        .read_text(encoding="utf8")
        .splitlines()
    ]
    assert len(quiz) == 144 and all(set(r) == {"key", "prompt"} for r in quiz)
