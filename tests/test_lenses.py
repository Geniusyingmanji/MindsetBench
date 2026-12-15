from collections import Counter

import pytest

from mindsetbench.lenses import LETTERS, ROOT, choices, evaluate, read, solve_jobs

ROWS = read(ROOT / "keys.jsonl")


def test_lenses_release():
    assert (
        len(ROWS)
        == len({r["key"] for r in ROWS})
        == len({r["target"]["answer"] for r in ROWS})
        == 192
    )
    assert sorted(Counter(r["lens"] for r in ROWS).values()) == [16] * 12
    assert sorted(Counter(r["group"] for r in ROWS).values()) == [4] * 48
    assert read(ROOT / "select.jsonl") == [choices(r) for r in ROWS]
    for slot in ("oracle", "foil"):
        assert Counter(r[slot] for r in ROWS) == dict.fromkeys(LETTERS, 32)
    for r in ROWS:
        assert set(r["options"]) == set(LETTERS)
        assert r["oracle"] != r["foil"]
        assert r["target"]["answer"] not in choices(r)["prompt"]
        assert all("：" in s["problem"] for s in r["options"].values())


def test_blind_runs_and_diagnostics():
    picks = [
        dict(key=r["key"], answer=r["oracle" if i % 2 else "foil"]) for i, r in enumerate(ROWS)
    ]
    jobs, links = solve_jobs(ROWS, picks)
    prompts = {j["key"]: j["prompt"] for j in jobs}
    assert len(prompts) == 768
    assert all(set(j) == {"key", "prompt"} for j in jobs)
    responses = []
    for i, r in enumerate(ROWS):
        exposed = {}
        for link in links:
            if link["task"] != r["key"]:
                continue
            name = link["condition"]
            text = prompts[link["key"]]
            exposed[name] = text
            assert r["target"]["problem"] in text
            assert r["target"]["answer"] not in text
            responses.append(
                dict(
                    key=link["key"],
                    answer=r["target"]["answer"]
                    if name == "oracle" or (name == "selected" and i % 2)
                    else "?",
                )
            )
        assert exposed["selected"] == exposed["oracle" if i % 2 else "foil"]
        assert "例题" not in exposed["alone"]
    report = evaluate(ROWS, picks, responses)
    s = report["overall"]
    assert s["retrieval"] == s["realized_gain"] == s["retrieval_gap"] == 0.5
    assert s["miss_and_oracle_rescues"] == 96 and s["same_prompt_disagreement"] == 0
    assert len(report["schema"]) == 48 and len(report["lens"]) == 12
    for bad in (responses[1:], [*responses, responses[0]]):
        with pytest.raises(ValueError):
            evaluate(ROWS, picks, bad)
    with pytest.raises(ValueError):
        solve_jobs(ROWS, [*picks[:-1], dict(key=picks[-1]["key"], answer="Z")])
    with pytest.raises(ValueError):
        evaluate(ROWS, [dict(key=r["key"], answer=r["oracle"]) for r in ROWS], responses)


def test_all_possible_selections_and_cohorts():
    for cohort in (ROWS[:96], ROWS[96:]):
        for field in ("oracle", "foil"):
            assert Counter(r[field] for r in cohort) == dict.fromkeys(LETTERS, 16)
    index = {r["key"]: r for r in ROWS}
    for letter in LETTERS:
        jobs, links = solve_jobs(ROWS, [dict(key=r["key"], answer=letter) for r in ROWS])
        prompts = {j["key"]: j["prompt"] for j in jobs}
        for link in links:
            if link["condition"] == "selected":
                r = index[link["task"]]
                text = prompts[link["key"]]
                assert r["options"][letter]["solution"] in text
                assert r["target"]["answer"] not in text
