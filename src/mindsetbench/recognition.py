"""Structure recognition: judge relations, not the answers to the embedded problems."""

import json
from collections import Counter, defaultdict
from itertools import combinations
from math import comb
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2] / "data" / "recognition"
LABELS = ("同构", "近类", "异类")
STANDARD = (
    "只比较建模结构，不求题目答案。比较对象的功能、已知与未知、约束和目标，允许数值、规模、单位及表述变化。"
    "同构：核心生成关系和目标可逐项对齐，不改变求解逻辑；近类：共享特定问题骨架，但关键关系或优化目标必须改变；"
    "异类：不共享特定骨架。仅同属方程、概率或优化不足以判为近类。"
)


def read(path):
    return [
        json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()
    ]


def relation(a, b):
    if a["schema"] == b["schema"]:
        return LABELS[0]
    return LABELS[1] if a["family"] == b["family"] else LABELS[2]


def fraction(n, d):
    return n / d if d else 0.0


def f1(gold, pred):
    return 1.0 if not gold and not pred else fraction(2 * len(gold & pred), len(gold) + len(pred))


def partition(answer, items):
    if not isinstance(answer, list) or not answer:
        raise ValueError("expected a list of groups")
    mapping = {}
    for i, part in enumerate(answer):
        if not isinstance(part, list) or not part:
            raise ValueError("invalid group")
        for label in part:
            if not isinstance(label, str) or label not in items or label in mapping:
                raise ValueError("invalid member")
            mapping[label] = i
    if set(mapping) != set(items):
        raise ValueError("missing item")
    return mapping


def cluster_metrics(gold, answer, items):
    # Pair-count form of the adjusted Rand index, invariant to renaming groups.
    g = partition(gold, items)
    p = partition(answer, items)

    def links(group):
        return {pair for pair in combinations(items, 2) if group[pair[0]] == group[pair[1]]}

    x, y = links(g), links(p)
    expected = len(x) * len(y) / comb(len(items), 2)
    denom = (len(x) + len(y)) / 2 - expected
    ari = (len(x & y) - expected) / denom if denom else float(x == y)
    return dict(exact=int(x == y), pair_f1=f1(x, y), ari=ari)


def checked_set(answer, items):
    if (
        not isinstance(answer, list)
        or not all(isinstance(x, str) and x in items for x in answer)
        or len(set(answer)) != len(answer)
    ):
        raise ValueError("expected unique option labels")
    return set(answer)


def grade(record, answer):
    task = record["task"]
    gold = record["answer"]
    if task == "cluster":
        return cluster_metrics(gold, answer, record["items"])
    if task == "retrieve":
        selected = checked_set(answer, record["items"])
        truth = set(gold)
        return dict(
            exact=int(truth == selected),
            set_f1=f1(truth, selected),
            foil_hit=int(record["foil"] in selected),
        )
    if task == "map":
        if checked_set(answer, gold) != set(gold):
            raise ValueError("not a bijection")
        return dict(
            exact=int(answer == gold),
            role_accuracy=mean(a == b for a, b in zip(answer, gold, strict=True)),
        )
    if task == "schema":
        if (
            not isinstance(answer, dict)
            or set(answer) != set(gold)
            or any(
                not isinstance(v, str) or v not in "ABCD" or len(v) != 1 for v in answer.values()
            )
        ):
            raise ValueError("bad structure card")
        return dict(exact=int(answer == gold), **{k: int(v == answer[k]) for k, v in gold.items()})
    if task != "pair" or answer not in LABELS:
        raise ValueError("unknown relation")
    return dict(exact=int(answer == gold))


def evaluate(rows, results):
    by_key = {}
    for r in results:
        if (
            not isinstance(r, dict)
            or not isinstance(r.get("key"), str)
            or r["key"] in by_key
            or "answer" not in r
        ):
            raise ValueError("invalid or duplicate key")
        by_key[r["key"]] = r["answer"]
    if not rows or set(by_key) != {r["key"] for r in rows}:
        raise ValueError("missing or extra results")
    grouped = defaultdict(list)
    confusion = defaultdict(Counter)
    invalid = []
    for row in rows:
        pred = by_key[row["key"]]
        task = row["task"]
        try:
            metrics = grade(row, pred)
        except ValueError:
            invalid.append(row["key"])
            pred = "无效"
            metrics = dict.fromkeys(grade(row, row["answer"]), 0)
        grouped[task].append((row, metrics))
        if task == "pair":
            confusion[row["answer"]][pred] += 1
    report = {"invalid": invalid}
    for task, items in grouped.items():
        out = report[task] = dict(
            n=len(items), **{k: mean(m[k] for _, m in items) for k in items[0][1]}
        )
        if task == "pair":
            out["confusion"] = dict(confusion)
            out["macro_f1"] = mean(
                fraction(
                    2 * confusion[v][v],
                    sum(confusion[v].values()) + sum(confusion[x][v] for x in LABELS),
                )
                for v in LABELS
            )
            for tag in ("cross_surface", "same_surface", "legacy"):
                vals = [m["exact"] for r, m in items if r["tag"] == tag]
                if vals:
                    out[tag] = mean(vals)
        if task == "retrieve":
            for n in range(4):
                vals = [m["exact"] for r, m in items if len(r["answer"]) == n]
                if vals:
                    out[f"exact_{n}"] = mean(vals)
    return report
