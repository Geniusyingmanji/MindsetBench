import json
import re
import zlib
from collections import Counter
from itertools import permutations

import pytest

from mindsetbench.crossmind import ROOT, Episode, grade, load, render
from mindsetbench.models.prompt import Condition
from mindsetbench.open_tasks import build_open_prompt, load_open_suite


def test_crossmind_inventory():
    rows = load()
    assert len(rows) == 100
    assert Counter(r["schema"] for r in rows.values()).most_common() == [
        (x, 5) for x in dict.fromkeys(r["schema"] for r in rows.values())
    ]
    assert Counter(r["track"] for r in rows.values()) == dict(
        write=15, repair=15, science=15, interactive=15, image=15, open=15, chain=10
    )
    for r in rows.values():
        if r["track"] == "open":
            with pytest.raises(ValueError):
                grade(r, "generated")
            continue
        assert grade(r, r["answer"]) and not grade(r, r["probe"])
        if r["track"] == "chain" and r["hop"] > 1:
            previous = rows[r["chain"] + f"-{r['hop'] - 1:02}"]
            assert r["source"]["problem"] == previous["question"]
            assert previous["answer"] in r["source"]["solution"]
    jobs = [
        json.loads(line)
        for line in (ROOT / "prompts.jsonl").read_text(encoding="utf8").splitlines()
    ]
    relay = [
        json.loads(line) for line in (ROOT / "chains.jsonl").read_text(encoding="utf8").splitlines()
    ]
    assert len(jobs) == 300 and len(relay) == 40
    assert all(rows[j["id"]]["track"] != "chain" for j in jobs)
    assert all(j["split_group"] == rows[j["id"]]["chain"] for j in relay)
    jobs.extend(relay)
    assert len({j["session"] for j in jobs}) == 340
    assert len({(j["id"], j["condition"]) for j in jobs}) == 340
    for job in jobs:
        assert set(job) == {"id", "condition", "text", "image", "session", "split_group"}
        if job["condition"] == "target-only":
            assert job["text"] == "目标题：" + rows[job["id"]]["question"]


def test_shortcuts():
    rows = list(load().values())
    assert len({re.sub(r"\d+", "#", r["question"]) for r in rows}) >= 90
    closed = [r for r in rows if r["track"] != "open"]
    for r in closed:
        assert str(r["answer"]) not in r["question"]
        if r["track"] == "interactive":
            assert all(cost > r["budget"] for cost in r["greedy_costs"])
        for other in closed:
            if r["id"] != other["id"] and r["track"] == other["track"]:
                assert not grade(r, other["answer"]), (r["id"], other["id"])


def test_crossmind_media():
    for r in load().values():
        if r["track"] != "image":
            continue
        blob = (ROOT / r["image"]).read_bytes()
        stream = zlib.decompress(blob[41:-16])
        pixels = [
            int(stream[(y * 32 + 16) * 257 + 1 + x * 32 + 16] < 100)
            for y in range(8)
            for x in range(8)
        ]
        assert pixels == r["pixels"]
        ops = r["task"]["ops"]
        for length in range(1, len(r["answer"]) + 1):
            for code in permutations(ops, length):
                code = "".join(code)
                if render(ops, code) == pixels:
                    assert grade(r, code)


def test_crossmind_interaction():
    for r in load().values():
        if r["track"] != "interactive":
            continue
        t = r["task"]
        assert r["budget"] < r["static"]
        if "profit" in t:
            assert [(b, "ABC"[v.index(max(v))]) for b, v in t["profit"]] == [
                tuple(item) for item in t["states"]
            ]

        def possible(ids, remaining, t=t):
            if len({t["states"][i][1] for i in ids}) == 1:
                return True
            for q, fee in enumerate(t["fees"]):
                if fee > remaining:
                    continue
                left = {j for j in ids if t["states"][j][0][q] == "0"}
                if (
                    left
                    and ids - left
                    and possible(left, remaining - fee)
                    and possible(ids - left, remaining - fee)
                ):
                    return True
            return False

        assert not possible(set(range(8)), r["budget"] - 1)
        e = Episode(t, 0)
        e.step(0)
        with pytest.raises(ValueError):
            e.step(0)
        e.step("A")
        with pytest.raises(ValueError):
            e.step(1)


def test_crossmind_open():
    for path in (ROOT / "open").glob("*.json"):
        suite = load_open_suite(path)
        for t in suite.tasks:
            for condition in (Condition.TARGET_ONLY, Condition.WITH_SOURCE):
                first = build_open_prompt(suite, t, condition, "initial").user
                second = build_open_prompt(suite, t, condition, "revision", "draft-913").user
                assert "draft-913" in second
                for e in t.revision_evidence:
                    assert e.text not in first and e.text in second


def test_crossmind_expression_scope():
    r = load()["CM-01-01"]
    for bad in ["x.real", "f(x)", "x**9", "[x]", "x//0", "x+256", "x if z else ()"]:
        assert not grade(r, bad)
    assert grade(r, "(" + r["answer"] + ")")
