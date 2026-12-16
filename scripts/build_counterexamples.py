"""Generate paired hidden mechanisms and frozen, independently auditable tasks."""

# ruff: noqa: E501
import argparse
import json
from collections import Counter
from itertools import combinations, product
from pathlib import Path
from random import Random

from mindsetbench.counterexamples import LABELS, cost, prediction, query_prompt

ROOT = Path(__file__).resolve().parents[1] / "data" / "counterexamples"
BITS = ["".join(s) for s in product("01", repeat=6)]


# The operators are explicitly part of the contract. No expression is evaluated as code.
def rules(k, x):
    a, b, c, d, e, f = x
    left = sum(x[:3])
    right = sum(x[3:])
    n = left + right
    if k == 0:
        return [left >= 2 and right >= 1, left >= 1 and right >= 2, left >= 2 or right >= 2, n >= 3]
    if k == 1:
        return [
            (a and b) or (c and d) or (e and f),
            (a or b) and (c or d) and (e or f),
            n >= 3,
            (a and c) or (b and e) or (d and f),
        ]
    if k == 2:
        return [left % 2 == right % 2, left % 2 != 0 and right % 2 != 0, left == right, n % 3 == 0]
    if k == 3:
        return [
            a + b + c + d >= 2 and not e,
            (a + b + c + d >= 2 and not e) or f,
            a + b + c + d + f >= 3 and not e,
            a + b + c + d >= 3 or (f and not e),
        ]
    if k == 4:
        return [
            2 * a + b + 2 * c + d + e + f >= 5,
            a + b + c + d + 2 * e + 2 * f >= 5,
            n >= 4,
            left * right >= 4,
        ]
    if k == 5:
        near = sum(x[j] * x[j + 1] for j in range(5))
        return [near >= 1, near + a * f >= 1, near >= 2, any(x[j] and x[j + 2] for j in range(4))]
    if k == 6:
        return [left > right, left >= right, left + f > right, a + c + e > b + d + f]
    if k == 7:
        return [
            a + b + c >= 1 and d + e + f >= 1,
            (a and d) or (b and e) or (c and f),
            a + b + c >= 2 and d + e + f >= 2,
            (a or d) and (b or e) and (c or f),
        ]
    if k == 8:
        return [n - max(a, b, c) >= 2, left >= 1 and right >= 2, max(a, b, c) + right >= 3, n >= 3]
    if k == 9:
        changes = sum(x[j] != x[j + 1] for j in range(5))
        return [changes >= 3, changes + (a != f) >= 5, changes == 2, changes >= 2 and f == 1]
    raise ValueError(k)


CARDS = """群体阈值|社区联署|舞台设备联调|灯光 音响 字幕 道具 场务 摄像|左组至少2且右组至少1|左组至少1且右组至少2|任一组至少2|六位总计至少3
串并联|电路测试|馆藏授权|作者 出版方 档案馆 捐赠人 策展人 代理人|ab、cd、ef中至少一对双真|ab、cd、ef每对至少一真|总数至少3|ac、be、df中至少一对双真
余数守恒|寄存器审计|乐谱和声标记|弦 管 鼓 琴 笛 钟|左右同奇偶|左右都为奇数|左右数量相等|总数是3的倍数（含0）
例外优先|校务流程|媒体发布|署名 版权 时效 复核 冻结 特批|前四至少2且e假|（前四至少2且e假）或f真|abcd与f共至少3且e假|前四至少3或（f真且e假）
加权决策|广告选择|项目评议|进度 质量 成本 合作 影响 传承|a和c权重2，其余1，得分至少5|e和f权重2，其余1，得分至少5|总数至少4|左右数量的乘积至少4
边界效应|运输排班|环形展厅|东厅 西厅 南厅 北厅 主厅 序厅|直线相邻双真对至少1|含首尾相接的相邻双真对至少1|直线相邻双真对至少2（可重叠）|直线相距两个位置的双真对至少1
比较基线|市场评价|生态观测|林地 草地 湿地 河岸 湖区 山谷|左组比右组多|左组不少于右组|左组数量加f大于右组数量（右组仍含f）|ace中的真值数大于bdf中的真值数
互补配对|供应链|协作翻译|初译 术语 校注 复译 编排 编审|左右各至少1|ad、be、cf中有一对双真|左右各至少2|ad、be、cf每对至少1真
重复来源|新闻转载|天文记录|甲台 乙台 丙台 丁台 戊台 己台|总数减去左组中最大单个位值后至少2|左组至少1且右组至少2|左组折为有无一个位，加右组三位后至少3|总数至少3
序列切换|生产线|节奏编排|序曲 主歌 间奏 副歌 过门 尾声|相邻值变化至少3次|算上首尾相接，变化至少5次|恰好变化2次|变化至少2次且f真"""


def generate(seed=612):
    rng = Random(seed)
    rows = []
    seen = set()
    labels = list(combinations(LABELS, 2)) * 8 + [("A", "D"), ("B", "C")]
    rng.shuffle(labels)
    for k, line in enumerate(CARDS.splitlines()):
        family, source, dest, fields, *descs = line.split("|")
        tables = ["".join(str(int(rules(k, list(map(int, b)))[j])) for b in BITS) for j in range(4)]
        assert len(set(tables)) == 4
        pairs = list(combinations(range(4), 2))
        rng.shuffle(pairs)
        for idx in range(5):
            for _ in range(5000):
                h1, h2 = pairs[(idx + _ // 100) % 6]
                same = [j for j in range(64) if tables[h1][j] == tables[h2][j]]
                diff = sorted(set(range(64)) - set(same))
                if len(diff) < 4 or len(same) < 10:
                    continue
                observed = rng.sample(same, 6)
                if len({tables[h1][j] for j in observed}) != 2:
                    continue
                if any(
                    all(tables[h][j] == tables[h1][j] for j in observed)
                    for h in range(4)
                    if h not in (h1, h2)
                ):
                    continue
                w = [rng.randint(1, 6) for _ in range(6)]
                prices = {j: cost({"weights": w}, BITS[j]) for j in diff}
                minimum = min(prices.values())
                if minimum < 2:
                    continue
                best = sorted(BITS[j] for j in diff if prices[j] == minimum)
                controls = [
                    t
                    for t in same
                    if t not in observed and cost({"weights": w}, BITS[t]) == minimum
                ]
                if not controls:
                    continue
                control = rng.choice(controls)
                if len(diff) - len(best) < 3:
                    continue
                targets = rng.sample([x for x in diff if BITS[x] not in best], 3) + rng.sample(
                    [x for x in same if x not in observed and x != control], 3
                )
                rng.shuffle(targets)
                signs = ["".join(tables[h][j] for j in targets) for h in (h1, h2)]
                if any(len(set(s)) < 2 for s in signs):
                    continue
                break
            else:
                raise ValueError((k, idx))
            left, right = labels.pop()
            ids = {left: h1, right: h2}
            remaining = sorted(set(range(4)) - {h1, h2})
            rng.shuffle(remaining)
            ids.update(zip(sorted(set(LABELS) - set(ids)), remaining, strict=True))
            prior = rng.choice([left, right])
            records = {BITS[j]: tables[h1][j] for j in observed}
            setup = (
                f"{source}模拟器。输入为按abcdef排列的六位0/1串，1表示真。左组abc、右组def，数量均指真值数。未说明时按直线顺序。满足规则输出1，否则0。真实规则恰为以下之一：\n"
                + "\n".join(f"{label}：{descs[ids[label]]}" for label in LABELS)
                + f"\n现有无误记录：{records}。前人暂定{prior}，不保证正确。不能重复查询或测试保留输入{sorted(BITS[t] for t in targets)}。费用为所有置1位置的权重之和，依次为{w}。"
            )
            names = fields.split()
            rng.shuffle(names)
            columns = rng.sample(names, 6)
            while columns == names:
                columns = rng.sample(names, 6)
            vectors = ["".join(BITS[j][names.index(c)] for c in columns) for j in targets]
            transfer = f"迁移到虚构的{dest}任务，沿用真实规则。abcdef依次对应{'、'.join(names)}。新记录列序改为{'、'.join(columns)}。记录依次为{'、'.join(vectors)}。"
            assert setup not in seen
            seen.add(setup)
            for truth in (left, right):
                rows.append(
                    dict(
                        pair=f"W{k + 1:02}-{idx + 1}",
                        family=family,
                        setup=setup,
                        transfer=transfer,
                        truth=truth,
                        prior=prior,
                        weights=w,
                        observed=records,
                        possible=left + right,
                        tables={label: tables[ids[label]] for label in LABELS},
                        targets={
                            label: "".join(tables[ids[label]][j] for j in targets)
                            for label in LABELS
                        },
                        target_inputs=[BITS[j] for j in targets],
                        columns=columns,
                        names=names,
                        vectors=vectors,
                        optimal=best,
                        min_cost=minimum,
                        control=BITS[control],
                    )
                )
    rng.shuffle(rows)
    for n, r in enumerate(rows, 1):
        r["key"] = f"CE{n:03}"
    return rows


def build(seed):
    rows = generate(seed)
    quiz = []
    review = ["# 反例学习 · 开发集", "每对初始任务相同，仅隐藏真值不同。下列示例用最小成本测试。"]
    for r in rows:
        quiz.append(dict(key=r["key"], prompt=query_prompt(r)))
    for r in sorted(rows, key=lambda x: (x["pair"], x["truth"])):
        opt = r["optimal"][0]
        h, s = prediction(r, opt)
        review.extend(
            [
                f"## {r['key']} · {r['pair']} · {r['family']}",
                query_prompt(r),
                f"相容集 {r['possible']}，最低成本 {r['min_cost']}，最优测试 {r['optimal']}。",
                f"实测 {opt} → {r['tables'][h][int(opt, 2)]}；同价对照 {r['control']} 不能区分。",
                r["transfer"],
                f"修订与迁移：{h};{s}",
            ]
        )

    def lines(items):
        return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in items)

    rates = Counter(x for r in rows for x in r["optimal"])
    audit = dict(
        seed=seed,
        worlds=len(rows),
        distinct_setups=len({r["setup"] for r in rows}),
        truth=Counter(r["truth"] for r in rows),
        confirmed=sum(r["prior"] == r["truth"] for r in rows),
        families=Counter(r["family"] for r in rows),
        best_constant_minimum_hits=max(rates.values()),
    )
    return {
        "keys.jsonl": lines(rows),
        "query.jsonl": lines(quiz),
        "review.md": "\n\n".join(review) + "\n",
        "audit.json": json.dumps(audit, ensure_ascii=False, indent=2) + "\n",
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=612)
    p.add_argument("--check", action="store_true")
    p.add_argument(
        "--out", type=Path, default=Path(__file__).resolve().parents[1] / "data" / "counterexamples"
    )
    args = p.parse_args()
    if not args.check:
        args.out.mkdir(exist_ok=True, parents=True)
    for name, text in build(args.seed).items():
        path = args.out / name
        if args.check:
            if path.read_text(encoding="utf8") != text:
                raise ValueError(name)
        else:
            path.write_text(text, encoding="utf8", newline="\n")
