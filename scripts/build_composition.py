"""Generate a local 2x2 demonstration intervention with structural ablation checks."""

# ruff: noqa: E501
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from random import Random

from check_composition import audit
from composition_tasks import families

from mindsetbench.lenses import ROOT, lines, read

OVERRIDES = {
    ("portfolio", 0): (
        "最坏情形",
        "三种天气下两条路分别可送达(8,6,4)和(5,5,5)件，预选一条，如何保证最多？",
        "按每条路线单独取最低值4与5，选择第二条。不能在知道天气后重选。",
    ),
    ("geometry", 1): (
        "干预成本",
        "修图方案甲残余误差4、花费6，乙残余误差7、花费1，二者等价计损失，如何取舍？",
        "比较总损失10和8，保留残差较大但总损失较小的乙。",
    ),
    ("scheduling", 0): (
        "先后依赖",
        "甲先于乙，乙先于丙。先完成丙能否通过后补手续满足条件？",
        "不能。只从前提已满足的任务中选择，甲乙丙是唯一合法顺序。",
    ),
    ("scheduling", 1): (
        "切换代价",
        "机器加工三件各2小时，类型交替，两次切换各1小时。第三件何时完工？",
        "首件2，次件5，第三件8；换型不仅改变当件，也延后全部后继。",
    ),
    ("archive", 1): (
        "干预成本",
        "改动一个术语可修复7处但需5小时，另一处修复5处只要1小时，每处与每小时等权。哪项净收益高？",
        "两者净收益为2和4，选后者，不能只数修复位置。",
    ),
    ("inventory", 1): (
        "非对称损失",
        "两种预测分别导致少备3件或多备5件，缺一罚3，多一罚1，选哪种？",
        "前者损失9，后者损失5；不能直接比较误差件数。",
    ),
}


def rank(plans, score, a, b):
    records = []
    for p in plans:
        item = score(p, a, b)
        if item is not None:
            value, why = item
            records.append((-value, p, why))
    return sorted(records)


def text(plan):
    return "".join(map(str, plan))


def generate(seed):
    library = {r["group"]: r for r in read(ROOT / "keys.jsonl")}
    rng = Random(seed)
    rows = []
    rejections = Counter()
    seen = set()
    for fn, ia, ib, trap_a, trap_b, topics in families():
        sources = []
        for index, number in enumerate([ia, ib]):
            r = library[f"S{number:02}"]
            if (fn.__name__, index) in OVERRIDES:
                name, q, sol = OVERRIDES[fn.__name__, index]
                sources.append(dict(name=name, problem=q, solution=sol))
            else:
                sources.append(dict(name=r["schema"], **r["options"][r["oracle"]]))
        orders = [0, 1] * 5
        rng.shuffle(orders)
        for topic, reverse in zip(topics.split(), orders, strict=True):
            for _ in range(3000):
                state = rng.getstate()
                q, plans, score = fn(rng)
                full = rank(plans, score, True, True)
                if len(full) < 4 or full[0][0] == full[1][0]:
                    rejections["degenerate_or_tie"] += 1
                    continue
                neg, best, why = full[0]
                probes = []
                reduced = []
                for a, b, trap in [(False, True, trap_a), (True, False, trap_b)]:
                    pool = rank(plans, score, a, b)
                    winners = {plan for value, plan, _ in pool if value == pool[0][0]}
                    reduced.append(winners)
                    p = pool[0][1]
                    actual = score(p, True, True)
                    probes.append(
                        dict(
                            rule=trap,
                            plans=sorted(map(text, winners)),
                            representative=text(p),
                            actual="不可行"
                            if actual is None
                            else str(
                                -actual[0]
                                if fn.__name__
                                in ["inventory", "geometry", "cache", "calibration", "scheduling"]
                                else actual[0]
                            ),
                        )
                    )
                if any(best in winners for winners in reduced) or reduced[0] & reduced[1]:
                    rejections["shortcut_overlap"] += 1
                    continue
                negate = fn.__name__ in [
                    "inventory",
                    "geometry",
                    "cache",
                    "calibration",
                    "scheduling",
                ]
                value = neg if negate else -neg
                answer = f"{text(best)};{value};{full[1][0] - neg}"
                if answer in seen:
                    rejections["answer_collision"] += 1
                    continue
                seen.add(answer)
                order = "执行顺序" if fn.__name__ in ("audience", "scheduling") else "升序"
                question = (
                    topic
                    + "。"
                    + q
                    + (" 素材号从1起。" if fn.__name__ == "cache" else " 所有编号从0起。")
                    + f"方案按{order}连写编号，保留前导零。输出方案;最优目标值;禁用该完整方案后目标值变差的绝对量。数字用整数或最简分数。"
                )
                row = dict(
                    family=fn.__name__,
                    topic=topic,
                    sources=sources,
                    reverse=reverse,
                    problem=question,
                    answer=answer,
                    probes=probes,
                    options=len(full),
                    runner_up=text(full[1][1]),
                    reason=why,
                    second_value=str(full[1][0] if negate else -full[1][0]),
                )
                # Replay the winning decision against a separately regenerated instance.
                rerun = Random()
                rerun.setstate(state)
                fresh, _, check = fn(rerun)
                assert q == fresh and check(best, True, True)[0] == -neg
                rows.append(row)
                break
            else:
                raise ValueError((fn.__name__, topic, rejections))
    rng.shuffle(rows)
    for n, row in enumerate(rows, 1):
        row["key"] = f"C{n:03}"
    return rows, rejections


def build(seed):
    rows, rejections = generate(seed)
    for row in rows:
        audit(row)
    quiz = ["# 双图式试做"]
    review = ["# 双图式审阅稿", "每题同时给出两个错误规则的全部最优决策。数值按完整题面重算。"]
    for r in rows:
        quiz.extend(["## " + r["key"], r["problem"]])
    for r in sorted(rows, key=lambda r: r["family"]):
        a, b = r["sources"]
        review.extend(
            [
                f"## {r['key']} · {a['name']} × {b['name']}",
                r["problem"],
                "示范A：" + a["problem"] + a["solution"],
                "示范B：" + b["problem"] + b["solution"],
                f"参考答案：{r['answer']}。{r['reason']}。共{r['options']}个合法方案，次优例{r['runner_up']}的值为{r['second_value']}。",
            ]
        )
        for p in r["probes"]:
            review.append(
                f"忽略条件：{p['rule']}。简化模型最优集{p['plans']}，其中{p['representative']}在原题中为{p['actual']}。"
            )
    blob = lines(rows)
    manifest = dict(
        seed=seed,
        sha256=hashlib.sha256(blob.encode()).hexdigest(),
        targets=len(rows),
        rejected=rejections,
        legal_plans=sum(r["options"] for r in rows),
        families=Counter(r["family"] for r in rows),
        unique_answers=len({r["answer"] for r in rows}),
        unique_questions=len({r["problem"] for r in rows}),
    )
    return {
        "keys.jsonl": blob,
        "manifest.json": json.dumps(manifest, ensure_ascii=False, indent=2),
        "review.md": "\n\n".join(review),
        "quiz.md": "\n\n".join(quiz),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--out", type=Path, default=Path("artifacts/composition"))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    files = build(args.seed)
    if not args.check:
        args.out.mkdir(parents=True, exist_ok=False)
    for name, body in files.items():
        path = args.out / name
        if args.check:
            if body != path.read_text(encoding="utf8"):
                raise ValueError(name)
        else:
            path.write_text(body, encoding="utf8", newline="\n")
    print(files["manifest.json"])
