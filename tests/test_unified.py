import asyncio
import json
import sqlite3

import pytest

from mindsetbench.runner.providers import MockProvider
from mindsetbench.runner.unified import dataset, first, plan, run, summarize


def test_multi_model_resume(tmp_path):
    db = tmp_path / "mock.db"
    provider = MockProvider({}, default="?")

    def execute(limit, seed=7):
        return asyncio.run(
            run(
                db,
                ["rules"],
                ["left", "right"],
                provider,
                backend="mock",
                limit=limit,
                repeats=2,
                seed=seed,
            )
        )

    assert not execute(7)["complete"]
    assert provider.call_count == 7
    with pytest.raises(ValueError):
        execute(2, seed=6)
    full = execute(600)
    assert full["complete"] and full["new_calls"] == 569 and len(full["results"]) == 4
    assert all(
        item["metrics"]["none"] == 1 and item["metrics"]["learn"] == 0 for item in full["results"]
    )
    assert execute(1)["new_calls"] == 0
    with sqlite3.connect(db) as con:
        con.execute("UPDATE observations SET prompt_hash='bad'")
    with pytest.raises(ValueError, match="drift"):
        execute(1)


def test_lens_resume_and_invalid(tmp_path):
    def execute(db, raw, n):
        return asyncio.run(
            run(
                tmp_path / db,
                ["lenses"],
                ["m"],
                MockProvider({}, default=raw),
                backend="mock",
                limit=n,
            )
        )

    assert not execute("a", "A", 193)["complete"]
    resumed = execute("a", "A", 800)
    assert resumed["new_calls"] == 767
    assert resumed["results"][0]["metrics"]["overall"]["retrieval"] == pytest.approx(1 / 6)
    rejected = execute("b", "?", 1000)
    assert not rejected["complete"] and len(rejected["results"][0]["invalid_choices"]) == 192


def test_adapters():
    counts = plan(["rules", "recognition", "ultra", "lenses"], ["x"], 1)
    assert counts["total"] == 1657
    for name in ["recognition", "ultra"]:
        rows = dataset(name)
        answers = {}
        for r in rows:
            if name == "recognition":
                answers[r["key"], r["task"]] = (
                    r["answer"] if r["task"] == "pair" else json.dumps(r["answer"])
                )
            else:
                a = ";".join(x["value"] for x in r["target"]["answer"]["parts"])
                for j in first(name, [r]):
                    answers[j["id"], j["condition"]] = "ANSWER: " + a
        report = summarize(name, rows, answers)
        assert (
            report["pair"]["exact"] if name == "recognition" else report["target-only"]["both"]
        ) == 1


def test_paired_diagnostics():
    rows = [
        dict(key=str(i), pair="p", schema="s", target=dict(answer=str(i)), probe=str(1 - i))
        for i in range(2)
    ]
    results = {
        (str(i), arm): str(i if arm == "source" else 1 - i)
        for i in range(2)
        for arm in ["alone", "source", "foil"]
    }
    report = summarize("paired", rows, results)
    assert report["paired_gain"] == 1 and report["foil"]["probe_rate"] == 1


def test_generated_pairs(monkeypatch):
    from collections import defaultdict
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from paired_worlds import generate

    rows, _ = generate(163)
    assert len(rows) == len({r["target"]["problem"] for r in rows}) == 192
    assert len({r["target"]["answer"] for r in rows}) == 192
    pairs = defaultdict(list)
    for r in rows:
        pairs[r["pair"]].append(r)
    assert len(pairs) == 96
    for left, right in pairs.values():
        assert left["probe"] == right["target"]["answer"]
        assert right["probe"] == left["target"]["answer"]
        assert left["source"] == right["source"] and left["foil"] == right["foil"]
    for j in first("paired", rows):
        assert j["id"] not in j["text"]
