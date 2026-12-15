"""Blinded select-then-solve protocol. Public jobs have opaque IDs only."""

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from statistics import mean

ROOT = Path(__file__).resolve().parents[2] / "data" / "lenses"
LETTERS = "ABCDEF"
CONDITIONS = ("alone", "oracle", "selected", "foil")


def lines(rows):
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


def read(path):
    return [
        json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()
    ]


def choices(row):
    items = "\n".join(f"{letter}. {src['problem']}" for letter, src in row["options"].items())
    return {
        "key": row["key"],
        "prompt": (
            "只选参考题，不解目标。哪个例子的关键关系和决策原则最值得迁移？"
            "不要只按词汇相似度。只输出一个大写字母。\n目标："
            + row["target"]["problem"]
            + "\n候选：\n"
            + items
        ),
    }


def checked(results, keys):
    values = {}
    for r in results:
        if (
            not isinstance(r, dict)
            or not isinstance(r.get("key"), str)
            or r["key"] in values
            or not isinstance(r.get("answer"), str)
        ):
            raise ValueError("every result requires a unique key and string answer")
        values[r["key"]] = r["answer"].strip()
    if set(values) != set(keys):
        raise ValueError("missing or extra results")
    return values


def solve_jobs(rows, picks):
    selected = checked(picks, [r["key"] for r in rows])
    jobs = []
    links = []
    for row in rows:
        choice = selected[row["key"]]
        if choice not in row["options"]:
            raise ValueError(f"invalid selection for {row['key']}")
        for condition, letter in zip(
            CONDITIONS, [None, row["oracle"], choice, row["foil"]], strict=True
        ):
            prefix = ""
            if letter:
                src = row["options"][letter]
                prefix = f"例题：{src['problem']}\n解答：{src['solution']}\n"
            text = (
                prefix
                + "任务："
                + row["target"]["problem"]
                + "\n只按提问顺序输出结果，字段以分号隔开。数值只写整数或最简分数；不写单位和说明。"
            )
            # Bind the run to the selected example and the frozen task text.
            key = hashlib.sha256(f"{row['key']}:{condition}:{choice}:{text}".encode()).hexdigest()[
                :16
            ]
            jobs.append({"key": key, "prompt": text})
            links.append({"key": key, "task": row["key"], "condition": condition, "choice": choice})
    Random(458).shuffle(jobs)
    return jobs, links


def correct(expected, raw):
    return expected == ";".join(x.strip() for x in raw.replace("；", ";").split(";"))


def summarize(group):
    n = len(group)
    d = {
        "n": n,
        "retrieval": mean(g["hit"] for g in group),
        "foil_selected": mean(g["trap"] for g in group),
    }
    for cond in CONDITIONS:
        d[cond] = mean(g[cond] for g in group)
    d.update(
        oracle_gain=d["oracle"] - d["alone"],
        realized_gain=d["selected"] - d["alone"],
        retrieval_gap=d["oracle"] - d["selected"],
        foil_harm=d["alone"] - d["foil"],
    )
    d["selection_by_outcome"] = dict(
        Counter(
            ("hit" if g["hit"] else "miss") + ("_correct" if g["selected"] else "_wrong")
            for g in group
        )
    )
    d["miss_and_oracle_rescues"] = sum(
        not g["hit"] and not g["selected"] and g["oracle"] for g in group
    )
    d["hit_but_wrong_twice"] = sum(
        g["hit"] and not g["selected"] and not g["oracle"] for g in group
    )
    d["same_prompt_disagreement"] = sum(g["hit"] and g["oracle"] != g["selected"] for g in group)
    d["recovered"] = sum(not g["alone"] and g["selected"] for g in group)
    d["damaged"] = sum(g["alone"] and not g["selected"] for g in group)
    return d


def evaluate(rows, picks, results):
    jobs, links = solve_jobs(rows, picks)
    outputs = checked(results, [j["key"] for j in jobs])
    index = {r["key"]: r for r in rows}
    by_task = defaultdict(dict)
    for link in links:
        key = link["task"]
        row = index[key]
        out = by_task[key]
        out.update(hit=link["choice"] == row["oracle"], trap=link["choice"] == row["foil"])
        out[link["condition"]] = correct(row["target"]["answer"], outputs[link["key"]])
    report = {"overall": summarize(list(by_task.values()))}
    for attr in ["lens", "schema"]:
        sub = defaultdict(list)
        for key, out in by_task.items():
            sub[index[key][attr]].append(out)
        report[attr] = {name: summarize(items) for name, items in sub.items()}
    return report
