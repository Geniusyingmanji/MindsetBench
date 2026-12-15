"""Rebuild blinded recognition trials and separate researcher keys."""

# ruff: noqa: E501
import argparse
import json
import re
from collections import Counter, defaultdict
from itertools import permutations
from random import Random
from string import ascii_uppercase as LETTERS

from mindsetbench.data.loader import load_cases
from mindsetbench.recognition import ROOT, STANDARD, relation


def load_bank():
    cards = []
    bank = []
    for line in (ROOT / "bank.txt").read_text(encoding="utf8").splitlines():
        if not line or line.startswith("#"):
            continue
        if line.startswith("@"):
            cards.append(
                dict(
                    zip(
                        ["name", "core", "rule", "goal", "boundary"],
                        line[1:].split("|"),
                        strict=True,
                    )
                )
            )
            continue
        q, roles = line.split("|")
        i = len(cards) - 1
        if len(bank) // 6 != i or len(set(roles.split())) != 4:
            raise ValueError(line)
        bank.append(
            dict(
                id=len(bank),
                text=q,
                roles=roles.split(),
                schema=i,
                family=i // 2,
                topic=len(bank) % 6,
            )
        )
    assert len(cards) == 12 and len(bank) == len({x["text"] for x in bank}) == 72
    assert all(cards[j]["core"] == cards[j ^ 1]["core"] for j in range(12))
    extra = [
        x
        for x in (ROOT / "controls.txt").read_text(encoding="utf8").splitlines()
        if x and not x.startswith("#")
    ]
    assert len(extra) == 12
    for i, q in enumerate(extra):
        bank.append(dict(id=len(bank), text=q, schema=i, family=i // 2, topic=i % 6))
    return cards, bank


def pair_prompt(a, b):
    return f"{STANDARD}\n甲：{a}\n乙：{b}\n只答同构、近类、异类之一。"


def legacy():
    # Hand reviewed, not derived automatically from distance labels.
    examples = {
        "L1-E-01": ("同构", "独立重复、奇数多数决、反求最小次数"),
        "MH-B-1": ("同构", "取绝对差的消去操作及终值最小化"),
        "L2-F-05": ("同构", "单指数两点反演，初值换算为预处理"),
        "L3-A-01": ("近类", "资源上界改变路径状态"),
        "MH-G-3": ("近类", "目标增加未列明的组，须恢复其率"),
        "MH-D-3": ("近类", "时变概率替代恒定成功率"),
    }
    old = {c.id: c for c in load_cases()}
    pairs = [(i, i, *v) for i, v in examples.items()]
    pairs.extend(
        [
            ("L1-E-01", "L3-A-01", "异类", "多数决与约束路径"),
            ("MH-G-3", "MH-B-1", "异类", "分组标准化与消去不变量"),
            ("L2-F-05", "MH-D-3", "异类", "速率反演与序贯决策"),
        ]
    )
    for i, j, label, why in pairs:
        a = old[i].source.problem
        b = old[j].target.problem
        yield dict(
            task="pair",
            tag="legacy",
            source_id=i,
            target_id=j,
            prompt=pair_prompt(a, b),
            answer=label,
            reason=why,
            texts=[a, b],
        )


def numbered(items):
    return "\n".join(f"{LETTERS[i]}：{s}" for i, s in enumerate(items))


def trials(seed=187):
    rng = Random(seed)
    cards, bank = load_bank()
    rows = list(legacy())
    mappings = list(permutations(range(4))) * 3
    rng.shuffle(mappings)
    counts = list(range(4)) * 18
    rng.shuffle(counts)
    placements = Counter(dict.fromkeys(LETTERS[:10], 0))
    for a in bank[:72]:
        idx = a["id"]
        s = a["schema"]
        topic = a["topic"]
        card = cards[s]
        positive = bank[6 * s + (topic + 1) % 6]
        close = bank[6 * (s ^ 1) + topic]
        # Cross-context triples; same-context triples use independent controls below.
        near = bank[6 * (s ^ 1) + (topic + 2) % 6]
        unrelated = bank[6 * ((s + 2) % 12) + (topic + 1) % 6]
        for b in (positive, near, unrelated):
            left, right = rng.sample([a, b], 2)
            texts = [left["text"], right["text"]]
            tag = "same_surface" if a["topic"] == b["topic"] else "cross_surface"
            rows.append(
                dict(
                    task="pair",
                    prompt=pair_prompt(*texts),
                    texts=texts,
                    tag=tag,
                    answer=relation(a, b),
                    ids=[left["id"], right["id"]],
                    reason=card["rule"] + " / " + cards[b["schema"]]["rule"],
                )
            )

        others = [x for x in bank[:72] if x != a and x["schema"] == s]
        # Always include the same-story sibling plus an out-of-family same-context case.
        hits = rng.sample(others, counts[idx])
        if hits and topic == s % 6:
            hits[0] = bank[72 + s]
        choices = [*hits, close, bank[6 * ((s + 4) % 12) + topic]]
        pool = [x for x in bank if x["schema"] != s and x not in choices and x["topic"] != topic]
        choices += rng.sample(pool, 10 - len(choices))
        rng.shuffle(choices)
        # Spread set membership over candidate positions, including multi-hit trials.
        positions = sorted(placements, key=lambda x: (placements[x], rng.random()))[: len(hits)]
        placements.update(positions)
        misses = [x for x in choices if x not in hits]
        choices = [hits.pop() if letter in positions else misses.pop() for letter in LETTERS[:10]]
        items = LETTERS[:10]
        texts = [x["text"] for x in choices]
        answer = [
            label for label, x in zip(items, choices, strict=True) if relation(a, x) == "同构"
        ]
        rows.append(
            dict(
                task="retrieve",
                items=items,
                answer=answer,
                foil=items[choices.index(close)],
                texts=[a["text"], *texts],
                ids=[idx, *[x["id"] for x in choices]],
                prompt=STANDARD
                + "\n查询题："
                + a["text"]
                + "\n"
                + numbered(texts)
                + "\n只返回所有同构题编号的 JSON 数组，顺序不限，可能没有（答 []）。",
            )
        )

        b = bank[6 * s + (topic + 2) % 6]
        perm = mappings[idx]
        order = rng.sample(range(4), 4)
        left = [a["roles"][j] for j in order]
        right = [b["roles"][order[perm.index(j)]] for j in range(4)]
        hint = {
            0: "两种对象按各自对总量的单位贡献高低对齐。",
            1: "两类对象按数量的较多与较少对齐。",
            2: "按题面定义的正向顺序对齐。",
            3: "以题中固定编号的起点和顺行方向对齐。",
        }.get(s, "")
        rows.append(
            dict(
                task="map",
                ids=[idx, b["id"]],
                answer=[LETTERS[v] for v in perm],
                left=left,
                right=right,
                prompt=f"以下两题已知同构。{hint}按功能角色而非出现顺序一一对应，不计算数值。\n甲：{a['text']}\n乙：{b['text']}\n甲的角色顺序：{'、'.join(left)}\n乙的候选：\n{numbered(right)}\n按甲的顺序返回四个乙编号组成的 JSON 数组，各用一次。",
            )
        )

        group = [a, positive, bank[6 * s + (topic + 3) % 6]]
        base = "\n".join(f"{j}：{x['text']}" for j, x in enumerate(group, 1))
        answer = {}
        parts = []
        for field, title in [
            ("core", "共享问题骨架"),
            ("rule", "必须保持的具体关系"),
            ("boundary", "使这种直接类比失效的最近变化"),
        ]:
            correct = card[field]
            sibling = cards[s ^ 1][field]
            opts = list(dict.fromkeys([correct, sibling]))
            pool = sorted({x[field] for x in cards} - set(opts))
            opts += rng.sample(pool, 4 - len(opts))
            rng.shuffle(opts)
            answer[field] = LETTERS[opts.index(correct)]
            parts.append(f"{title}（{field}）\n" + numbered(opts))
        rows.append(
            dict(
                task="schema",
                ids=[x["id"] for x in group],
                answer=answer,
                free=base
                + "\n不解题。不出现题面实体名和数值，写出共享对象角色、必要关系、求解目标，并构造一个表面相似但不再同构的反例，说明破坏了哪条关系。",
                prompt=base
                + "\n"
                + "\n".join(parts)
                + "\n每栏选一项。仅返回键为 core、rule、boundary 且值为相应选项字母的 JSON 对象。",
            )
        )

    for a in bank[72:]:
        for s in (a["schema"], a["schema"] ^ 1, (a["schema"] + 2) % 12):
            b = bank[s * 6 + a["topic"]]
            texts = [x["text"] for x in rng.sample([a, b], 2)]
            rows.append(
                dict(
                    task="pair",
                    prompt=pair_prompt(*texts),
                    texts=texts,
                    ids=[a["id"], b["id"]],
                    tag="same_surface",
                    answer=relation(a, b),
                    reason=cards[a["schema"]]["rule"] + " / " + cards[s]["rule"],
                )
            )
    for j in range(12):
        # Sibling schemas present in the same trial; no announced cluster count.
        slots = [[6, 6, 4, 4], [5, 5, 4, 3, 3], [4, 4, 3, 3, 3, 3]][j % 3]
        families = rng.sample(range(6), 3)
        schemas = [2 * f + i for f in families for i in rng.sample([0, 1], 2)]
        selected = []
        for s, n in zip(schemas[: len(slots)], slots, strict=True):
            selected += rng.sample(bank[s * 6 : s * 6 + 6], n)
        rng.shuffle(selected)
        items = LETTERS[:20]
        by = defaultdict(list)
        for label, x in zip(items, selected, strict=True):
            by[x["schema"]].append(label)
        rows.append(
            dict(
                task="cluster",
                ids=[x["id"] for x in selected],
                items=items,
                answer=list(by.values()),
                prompt=STANDARD
                + "\n"
                + numbered([x["text"] for x in selected])
                + "\n把所有且仅有同构的题放在一起，近类分开。只返回编号组成的二维 JSON 数组，组内外顺序不限，全部编号各出现一次。",
            )
        )
    rng.shuffle(rows)
    for j, row in enumerate(rows, 1):
        row["key"] = f"R{j:03}"
    return rows


def overlap(a, b):
    def grams(x):
        x = re.sub(r"[^\u4e00-\u9fff]", "", x)
        return {x[i : i + 2] for i in range(len(x) - 1)}

    x, y = grams(a), grams(b)
    return len(x & y) / max(1, len(x | y))


def export():
    rows = trials()
    cards, _ = load_bank()

    def lines(xs):
        return "\n".join(json.dumps(x, ensure_ascii=False) for x in xs) + "\n"

    visible = [dict(key=r["key"], task=r["task"], prompt=r["prompt"]) for r in rows]
    free = [dict(key=r["key"], prompt=r["free"]) for r in rows if r["task"] == "schema"]
    guide = ["# 结构识别 | 审阅稿", "不将本文件发给受测者。"]
    for c in cards:
        guide.extend(
            [
                "## " + c["name"],
                c["core"] + "；" + c["rule"] + "；" + c["goal"] + "。失效：" + c["boundary"],
            ]
        )
    first = ["# 结构识别 | 试做样卷"]
    for task in ("pair", "retrieve", "map", "schema", "cluster"):
        candidates = [r for r in rows if r["task"] == task]
        for r in candidates:
            guide.extend(
                [
                    f"### {r['key']} · {task}",
                    r["prompt"],
                    "判分键："
                    + json.dumps(r["answer"], ensure_ascii=False)
                    + (" " + r["reason"] if r.get("reason") else ""),
                ]
            )
        item = next((r for r in candidates if set(r.get("ids", [])) == {0, 1}), candidates[0])
        first.extend(["## " + item["key"], item["prompt"]])
    retrieval = [r for r in rows if r["task"] == "retrieve"]

    def top(r):
        a, *rest = r["texts"]
        return r["items"][max(range(10), key=lambda j: overlap(a, rest[j]))]

    audit = {
        "counts": Counter(r["task"] for r in rows),
        "pair_labels": Counter(r["answer"] for r in rows if r["task"] == "pair"),
        "lexical_top1_correct_nonempty": sum(top(r) in r["answer"] for r in retrieval),
        "nonempty": sum(bool(r["answer"]) for r in retrieval),
        "lexical_top1_foil": sum(top(r) == r["foil"] for r in retrieval),
        "retrieval_sizes": Counter(len(r["answer"]) for r in retrieval),
        "position_hits": Counter(v for r in retrieval for v in r["answer"]),
        "retrieval_queries": len(retrieval),
        "unique_prompts": len({r["prompt"] for r in rows}),
        "mapping_permutations": len({tuple(r["answer"]) for r in rows if r["task"] == "map"}),
    }
    audit["labels_by_surface"] = {
        tag: Counter(r["answer"] for r in rows if r.get("tag") == tag)
        for tag in ["same_surface", "cross_surface", "legacy"]
    }
    return {
        "prompts.jsonl": lines(visible),
        "keys.jsonl": lines(rows),
        "free.jsonl": lines(free),
        "review.md": "\n\n".join(guide) + "\n",
        "sample.md": "\n\n".join(first) + "\n",
        "audit.json": json.dumps(audit, ensure_ascii=False, indent=2) + "\n",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, text in export().items():
        path = ROOT / name
        if args.check:
            if path.read_text(encoding="utf8") != text:
                raise ValueError(name)
        else:
            path.write_text(text, encoding="utf8", newline="\n")
