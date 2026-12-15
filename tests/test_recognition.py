from collections import Counter
from itertools import permutations

import pytest

from mindsetbench.recognition import LABELS, ROOT, evaluate, grade, read

ROWS = read(ROOT / "keys.jsonl")


def for_task(task):
    return [r for r in ROWS if r["task"] == task]


def test_blind_export():
    public = read(ROOT / "prompts.jsonl")
    assert public == [{k: r[k] for k in ("key", "task", "prompt")} for r in ROWS]
    assert (
        len(public) == len({r["key"] for r in public}) == len({r["prompt"] for r in public}) == 489
    )
    assert all(set(r) == {"key", "prompt"} for r in read(ROOT / "free.jsonl"))
    result = evaluate(ROWS, ROWS)
    assert not result["invalid"]
    assert all(result[k]["exact"] == 1 for k in ["pair", "retrieve", "map", "schema", "cluster"])
    for broken in (ROWS[1:], [*ROWS, ROWS[0]]):
        with pytest.raises(ValueError):
            evaluate(ROWS, broken)


def test_pair_labels():
    pairs = for_task("pair")
    assert Counter(r["answer"] for r in pairs) == dict.fromkeys(LABELS, 87)
    assert len({tuple(sorted(r["texts"])) for r in pairs}) == len(pairs)
    for tag in ("same_surface", "cross_surface", "legacy"):
        counts = Counter(r["answer"] for r in pairs if r["tag"] == tag)
        assert set(counts) == set(LABELS) and len(set(counts.values())) == 1
    for r in pairs:
        if "ids" in r:
            u, v = [j // 6 if j < 72 else j - 72 for j in r["ids"]]
            assert r["answer"] == ("同构" if u == v else "近类" if u // 2 == v // 2 else "异类")
    fixed = evaluate(pairs, [dict(key=r["key"], answer="同构") for r in pairs])["pair"]
    assert fixed["exact"] == pytest.approx(1 / 3)
    assert fixed["macro_f1"] == pytest.approx(1 / 6)


def test_sets_and_controls():
    rows = for_task("retrieve")
    assert Counter(len(r["answer"]) for r in rows) == dict.fromkeys(range(4), 18)
    assert set(Counter(s for r in rows for s in r["answer"]).values()) == {10, 11}
    for r in rows:
        assert len(set(r["texts"])) == 11
        assert r["foil"] not in r["answer"]
        assert grade(r, r["answer"][::-1])["exact"] == 1
        assert grade(r, [r["foil"]])["foil_hit"] == 1
        with pytest.raises(ValueError):
            grade(r, ["B", "B"])
    assert (
        evaluate(rows, [dict(key=r["key"], answer=[]) for r in rows])["retrieve"]["exact"] == 0.25
    )


def test_mapping_and_schema():
    assert Counter(tuple(r["answer"]) for r in for_task("map")) == dict.fromkeys(
        permutations("ABCD"), 3
    )
    raw = [
        s.split("|")[1].split()
        for s in (ROOT / "bank.txt").read_text(encoding="utf8").splitlines()
        if s and s[0] not in "@#"
    ]
    for r in for_task("map"):
        a, b = [raw[j] for j in r["ids"]]
        assert [r["right"][ord(v) - 65] for v in r["answer"]] == [
            b[a.index(role)] for role in r["left"]
        ]
    r = for_task("schema")[0]
    ans = dict(r["answer"])
    ans["rule"] = "B" if ans["rule"] == "A" else "A"
    assert grade(r, ans) == dict(exact=0, core=1, rule=0, boundary=1)


def test_partition_invariance():
    for r in for_task("cluster"):
        assert len(set(r["ids"])) == 20
        rev = [g[::-1] for g in r["answer"][::-1]]
        assert grade(r, rev) == dict(exact=1, pair_f1=1, ari=1)
        assert grade(r, [list(r["items"])])["ari"] == 0
        assert grade(r, [[x] for x in r["items"]])["ari"] == 0
        for invalid in (rev[1:], [*rev, rev[0]], None):
            with pytest.raises(ValueError):
                grade(r, invalid)
