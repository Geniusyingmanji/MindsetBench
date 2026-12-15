"""Build the joint retrieval and execution pilot."""

import argparse
import json
import re
from collections import Counter
from itertools import pairwise
from random import Random

from lens_extension import EXTRA, rivals
from lens_tasks import GENERATORS, contextual_foil

from mindsetbench.lenses import LETTERS, ROOT, choices, lines


def cards(filename):
    result = []
    for line in (ROOT / filename).read_text(encoding="utf8").splitlines():
        if not line or line.startswith("#"):
            continue
        lens, schema, domain, q, a, relation, boundary, foil, solution = line.split("|")
        result.append(
            dict(
                lens=lens,
                schema=schema,
                domain=domain,
                relation=relation,
                boundary=boundary,
                source=dict(problem=domain + "：" + q, solution=a),
                foil=dict(problem=foil, solution=solution),
            )
        )
    assert len(result) == 24 and len({c["schema"] for c in result}) == 24
    return result


def overlap(x, y):
    def grams(text):
        s = re.sub("[^一-龥]", "", text)
        return set(pairwise(s))

    a, b = grams(x), grams(y)
    return len(a & b) / max(1, len(a | b))


def cohort(bank, generators, offset=0):
    rng = Random(2145 + offset)
    rows = []
    for family, fn in enumerate(generators):
        group = bank[family * 4 : family * 4 + 4]
        assert len({x["lens"] for x in group}) == 1
        for variant in range(4):
            for j, target in enumerate(fn(variant)):
                idx = 4 * family + j
                card = bank[idx]
                row = dict(
                    lens=card["lens"],
                    schema=card["schema"],
                    relation=card["relation"],
                    boundary=card["boundary"],
                    group=f"S{offset + idx + 1:02}",
                    id=f"LT-{offset + idx + 1:02}-{variant + 1}",
                    target=target,
                    split="dev",
                )
                # Balance four examples per class without encoding the answer in the ID.
                if offset:
                    # Every foil shares a concept with the target but changes the objective or rule.
                    foil = dict(
                        problem=card["domain"] + "：" + card["foil"]["problem"],
                        solution=card["foil"]["solution"],
                    )
                    pool = [
                        ref
                        for c in bank
                        if c != card
                        for ref in (
                            c["source"],
                            dict(
                                problem=c["domain"] + "：" + c["foil"]["problem"],
                                solution=c["foil"]["solution"],
                            ),
                        )
                    ]
                    rng.shuffle(pool)
                    pool.sort(key=lambda x: -overlap(target["problem"], x["problem"]))
                    contextual, extra = rivals(idx, variant)
                    row.update(_pool=pool, _extra=extra, _foils=[contextual, foil], _card=card)
                    rows.append(row)
                    continue
                foil = contextual_foil(idx, variant)
                pool = [
                    source
                    for x in bank
                    if x != card
                    for source in (
                        x["source"],
                        dict(
                            problem=x["domain"] + "：" + x["foil"]["problem"],
                            solution=x["foil"]["solution"],
                        ),
                    )
                ]
                # Choose a mix of near and distant distractors. No target answers enter the pool.
                pool += [contextual_foil(j, variant) for j in range(len(bank)) if j != idx]
                rng.shuffle(pool)
                pool.sort(key=lambda x: -overlap(target["problem"], x["problem"]))
                # Extra controls ask a different question about the very same records.
                alternatives = [
                    ("若把全部17件均分给两人，多出几件？", "只取模2，17件余1。"),
                    (
                        "若AB、BC、AC三项分别收到6、7、8条独立申报，求总申报量。",
                        "每条记录独立计一次，合计21。",
                    ),
                    (
                        "固定编号共10个位置，随机挑一个，有4个被标记，命中率？",
                        "固定个体作分母，得2/5。",
                    ),
                    ("四类容量均为8，总量为12，若均分每类是多少？", "均分12除4得3。"),
                    (
                        "收入90，新增成本30，本期实际已付20，若不计替代机会，只审计应付未付款？",
                        "按合同总成本减已付数，尚欠10。",
                    ),
                    (
                        "甲乙逐份额外收益均为5，资源共6份，每方恰取3份。求双方合计收益。",
                        "固定配额，无须决策，合计30。",
                    ),
                    (
                        "运营方向另一方补偿20，另一方转账给第三方8，求另一方收到的净转账。",
                        "只追踪收付款，净收入12。",
                    ),
                    (
                        "甲乙两人全天各自完成第一项产量为6、9，分别只用半天，产量线性，共完成多少？",
                        "各人产量按时间缩放后相加，合计7.5。",
                    ),
                    (
                        "已参加总人数为30，每轮随机邀请其中5人，求首轮某人入选概率。",
                        "等可能抽样，概率1/6。",
                    ),
                    (
                        "剩余节点之间保留双向连接AB AC CD，从A到D的最短路径几步？",
                        "经C走两步，无直接连接。",
                    ),
                    (
                        "甲乙实际同类百分数为55和45，实际样本各半，汇总占比是多少？",
                        "等权混合，结果50%。",
                    ),
                    (
                        "两次肯定人数分别为25与40，独立抽取两人，各自群体100人，两人均肯定的概率？",
                        "独立抽取，概率为1/10。",
                    ),
                    (
                        "方案两类百分率为60和40，两类人数相同，求第一类肯定人数占所有肯定人数比例。",
                        "只在肯定者中重算构成，得3/5。",
                    ),
                    (
                        "A、B、C原始渠道各发送3次，汇编中每次出现两份完全相同的副本，共几份？",
                        "按存储记录计费，总计18份。",
                    ),
                    (
                        "试点前后分别为40与60，参照点不变。求试点期末值相对于原始水平的增长率。",
                        "用原始水平作分母，增长率50%。",
                    ),
                    (
                        "已核对100条，肯定60，否定40。再核对10条全肯定，求已核对记录肯定比例。",
                        "更新已知分母，得7/11。",
                    ),
                    (
                        "每小时完工量为12，持续3小时后每小时增加2，第四小时结束累计多少？",
                        "各时段累加，共50。",
                    ),
                    (
                        "任务A和B可同时开始，分别需4和5人，一起开工至少需要几人？",
                        "同时占用资源相加，共9人。",
                    ),
                    (
                        "开局有20件，五天累计流失4件，余下物品等分给四组，求每组件数。",
                        "按期末存量均分，每组4件。",
                    ),
                    (
                        "服务路径清单AB、AC、BC，等可能抽一条路径，包含环节A的概率？",
                        "三条中有两条包含A，得2/3。",
                    ),
                    (
                        "六条记录的前件全部为真，次位表示后件，有两个未知，已知值中至少几个否定才能使已知值的否定比例过半？",
                        "在四个已知值中至少需要三个否定。",
                    ),
                    (
                        "五条记录的标签均为P，默认期限10天，每项实际12天，问总时长相对默认合计增加几天。",
                        "各增2天，合计增加10天。",
                    ),
                    (
                        "五处候选允许同一名字出现，已知A在三处可选，求等概率抽一处时A可选的概率。",
                        "位置等概率，得3/5。",
                    ),
                    (
                        "五项查证费用分别为1、2、3、4、5，预算6，最多可查几项？",
                        "先取最便宜三项，第四项超预算。",
                    ),
                ]
                text, sol = alternatives[idx]
                row["_extra"] = dict(
                    problem=foil["problem"].split("：")[0] + "：" + text, solution=sol
                )
                row["_pool"] = pool
                row["_foils"] = [
                    foil,
                    dict(
                        problem=card["domain"] + "：" + card["foil"]["problem"],
                        solution=card["foil"]["solution"],
                    ),
                ]
                row["_card"] = card
                rows.append(row)
    # Each letter occurs equally often as a source and as a contextual distractor.
    rng.shuffle(rows)
    slots = [
        (letter, LETTERS[(n + 1 + j % 5) % 6])
        for j in range(16)
        for n, letter in enumerate(LETTERS)
    ]
    rng.shuffle(slots)
    ranks = Counter()
    for j, (r, (pos, foil)) in enumerate(zip(rows, slots, strict=True)):
        r.update(key=f"Q{offset * 4 + j + 1:03}", oracle=pos, foil=foil)
        card = r.pop("_card")
        pool = r.pop("_pool")
        extra = r.pop("_extra")
        foils = r.pop("_foils")
        similarities = {
            s["problem"]: overlap(r["target"]["problem"], s["problem"])
            for s in [*pool, *foils, extra, card["source"]]
        }
        possible = {}
        for trial in range(60):
            hard = trial % 5
            opts = pool[:hard] + rng.sample(pool[hard:], 4 - hard)
            if trial % 2:
                opts[-1] = extra
            rng.shuffle(opts)
            decoy = foils[trial // 30]
            candidate = {
                x: card["source"] if x == pos else decoy if x == foil else opts.pop()
                for x in LETTERS
            }
            rank = sorted(LETTERS, key=lambda x: -similarities[candidate[x]["problem"]]).index(pos)
            possible.setdefault(rank, candidate)
        chosen = min(possible, key=lambda v: ranks[v])
        ranks[chosen] += 1
        r["options"] = possible[chosen]
        assert len({v["problem"] for v in r["options"].values()}) == 6
        assert r["target"]["answer"] not in choices(r)["prompt"]
    return rows


def build():
    bank = cards("cards.txt")
    more = cards("extension.txt")
    rows = cohort(bank, GENERATORS) + cohort(more, EXTRA, len(bank))
    positions = [r["oracle"] for r in rows]
    assert (
        len(rows)
        == len({r["target"]["problem"] for r in rows})
        == len({r["target"]["answer"] for r in rows})
        == 192
    )
    quiz = []
    review = ["# Lenses | 研究稿", "同图式的四个实例是一个组，不作四个独立图式统计。"]
    for r in rows:
        quiz.extend(["## " + r["key"], choices(r)["prompt"]])
    for r in sorted(rows, key=lambda x: x["id"]):
        a = r["options"][r["oracle"]]
        b = r["options"][r["foil"]]
        t = r["target"]
        if r["id"].endswith("-1"):
            review.extend(
                [
                    f"## {r['group']} · {r['lens']} · {r['schema']}",
                    r["relation"],
                    "源示范：" + a["problem"] + " " + a["solution"],
                    "失效边界：" + r["boundary"],
                ]
            )
        review.extend(
            [
                f"### {r['id']} · {r['key']} · {t['model']}",
                t["problem"],
                "对照：" + b["problem"] + " " + b["solution"],
                f"指定源 {r['oracle']}，对照 {r['foil']}。答案：{t['answer']}。{t['solution']}",
            ]
        )

    def ranking(r):
        return sorted(
            LETTERS, key=lambda x: -overlap(r["target"]["problem"], r["options"][x]["problem"])
        )

    def lexical(r):
        return ranking(r)[0]

    audit = {
        "targets": len(rows),
        "by_lens": Counter(r["lens"] for r in rows),
        "schemas": len(bank) + len(more),
        "oracle_positions": Counter(positions),
        "foil_positions": Counter(r["foil"] for r in rows),
        "lexical_hits": sum(lexical(r) == r["oracle"] for r in rows),
        "lexical_ranks": Counter(ranking(r).index(r["oracle"]) + 1 for r in rows),
        "lexical_foils": sum(lexical(r) == r["foil"] for r in rows),
        "unique_digit_masked": len({re.sub(r"\d+", "#", r["target"]["problem"]) for r in rows}),
        "longest_hits": sum(
            max(LETTERS, key=lambda x: len(r["options"][x]["problem"])) == r["oracle"] for r in rows
        ),
    }
    return {
        "keys.jsonl": lines(rows),
        "select.jsonl": lines(choices(r) for r in rows),
        "quiz.md": "\n\n".join(quiz) + "\n",
        "review.md": "\n\n".join(review) + "\n",
        "audit.json": json.dumps(audit, ensure_ascii=False, indent=2) + "\n",
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    if not __debug__:
        raise ValueError("do not disable assertions")
    for name, text in build().items():
        path = ROOT / name
        if args.check:
            if path.read_text(encoding="utf8") != text:
                raise ValueError(name)
        else:
            path.write_text(text, encoding="utf8", newline="\n")
