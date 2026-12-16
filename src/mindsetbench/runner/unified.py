"""Offline-first job planning for nonuniform transfer protocols."""

import hashlib
import json
import sqlite3
from collections import defaultdict
from pathlib import Path
from random import Random
from statistics import mean

from mindsetbench import counterexamples, lenses, recognition, structure_lab
from mindsetbench.data.loader import load_cases
from mindsetbench.grading import grade_response
from mindsetbench.models.prompt import Condition, PromptArtifact
from mindsetbench.models.run import ModelRequest

DATA = lenses.ROOT.parent
SUITES = ("paired", "lenses", "recognition", "rules", "ultra", "composition", "counterexamples")
SYSTEM = "独立完成给定任务。只输出题目要求的答案。"


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def dataset(suite, paired=None):
    if suite in ("paired", "composition"):
        root = DATA.parent / "artifacts" / "composition"
        if suite == "paired":
            root = Path(paired) if paired else DATA.parent / "artifacts" / "paired-v2"
        raw = (root / "keys.jsonl").read_bytes()
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf8"))
        if hashlib.sha256(raw).hexdigest() != manifest["sha256"]:
            raise ValueError(f"{suite} snapshot changed")
        return lenses.read(root / "keys.jsonl")
    if suite == "rules":
        return lenses.read(DATA / "ultra/rule_key.jsonl")
    if suite == "ultra":
        return [c.model_dump(mode="json") for c in load_cases(DATA / "ultra/cases.jsonl")]
    if suite not in SUITES:
        raise ValueError(suite)
    return lenses.read(DATA / suite / "keys.jsonl")


def job(key, condition, text, system=SYSTEM):
    return dict(id=key, condition=condition, text=text, system=system)


def first(suite, rows):
    if suite == "counterexamples":
        for row in rows:
            yield job(row["key"], "query", counterexamples.query_prompt(row))
    elif suite == "composition":
        for row in rows:
            refs = [f"参考题：{s['problem']}\n解答：{s['solution']}\n" for s in row["sources"]]
            both = "".join(reversed(refs) if row["reverse"] else refs)
            for arm, prefix in zip(("alone", "A", "B", "AB"), ["", *refs, both], strict=True):
                yield job(row["key"], arm, prefix + "目标题：" + row["problem"])
    elif suite == "paired":
        for r in rows:
            for cond in ["alone", "source", "foil"]:
                prefix = (
                    ""
                    if cond == "alone"
                    else "例题：" + r[cond]["problem"] + "\n例解：" + r[cond]["solution"] + "\n"
                )
                yield job(
                    r["key"],
                    cond,
                    prefix
                    + r["target"]["problem"]
                    + "\n只写答案，按提问顺序以分号分隔。数字用整数或最简分数。",
                )
    elif suite == "lenses":
        for r in rows:
            yield job(r["key"], "select", lenses.choices(r)["prompt"])
    elif suite == "ultra":
        from mindsetbench.models.case import Case
        from mindsetbench.prompting.builders import build_prompt

        for r in rows:
            for c in [
                Condition.TARGET_ONLY,
                Condition.WITH_SOURCE,
                Condition.WITH_LURE,
                Condition.WITH_BOTH,
            ]:
                p = build_prompt(Case.model_validate(r).prompt_view(), c)
                yield job(r["id"], c.value, p.user, p.system)
    else:
        for r in rows:
            yield job(
                r["key"], r.get("task") if suite == "recognition" else r["condition"], r["prompt"]
            )


def picks(rows, outputs):
    return [dict(key=r["key"], answer=outputs[r["key"], "select"]) for r in rows]


def second(rows, outputs, suite="lenses"):
    if suite == "counterexamples":
        return [
            job(r["key"], arm, counterexamples.predict_prompt(r, outputs[r["key"], "query"], arm))
            for r in rows
            for arm in counterexamples.ARMS
        ]
    prompts, links = lenses.solve_jobs(rows, picks(rows, outputs))
    by_key = {p["key"]: p["prompt"] for p in prompts}
    return [job(link["task"], link["condition"], by_key[link["key"]]) for link in links]


def composition_report(rows, outputs):
    arms = ("alone", "A", "B", "AB")

    def stats(items):
        result = {"n": len(items)}
        hits = {}
        for arm in arms:
            preds = [outputs[r["key"], arm].replace("；", ";").split(";") for r in items]
            actions = [p[0].strip() for p in preds]
            hits[arm] = [
                lenses.correct(r["answer"], ";".join(p)) for r, p in zip(items, preds, strict=True)
            ]
            result[arm] = {
                "accuracy": mean(hits[arm]),
                "action": mean(
                    x == r["answer"].split(";")[0] for x, r in zip(actions, items, strict=True)
                ),
                "wrong_field_count": sum(len(p) != 3 for p in preds),
            }
            for i, name in enumerate(("omit_A", "omit_B")):
                result[arm][name] = mean(
                    x in r["probes"][i]["plans"] for x, r in zip(actions, items, strict=True)
                )
        zero, a, b, ab = (result[arm]["accuracy"] for arm in arms)
        result["interaction"] = ab - a - b + zero
        result["gain_over_better_single"] = ab - max(a, b)
        result["only_joint_correct"] = sum(
            w and not (x or y or z) for x, y, z, w in zip(*hits.values(), strict=True)
        )
        return result

    groups = defaultdict(list)
    for r in rows:
        groups[r["family"]].append(r)
    return dict(overall=stats(rows), families={k: stats(rs) for k, rs in groups.items()})


def summarize(suite, rows, outputs):
    if suite == "counterexamples":
        return counterexamples.summarize(rows, outputs)
    if suite == "composition":
        return composition_report(rows, outputs)
    if suite in ("recognition", "rules"):
        responses = []
        for j in first(suite, rows):
            raw = outputs[j["id"], j["condition"]]
            if suite == "recognition" and j["condition"] != "pair":
                try:
                    raw = json.loads(raw)
                except (ValueError, RecursionError):
                    raw = None
            responses.append(dict(key=j["id"], answer=raw))
        return (recognition if suite == "recognition" else structure_lab).evaluate(rows, responses)
    if suite == "lenses":
        selection = picks(rows, outputs)
        _, links = lenses.solve_jobs(rows, selection)
        return lenses.evaluate(
            rows,
            selection,
            [dict(key=x["key"], answer=outputs[x["task"], x["condition"]]) for x in links],
        )
    scores = defaultdict(lambda: defaultdict(list))
    copies = defaultdict(list)
    families = defaultdict(lambda: defaultdict(list))
    if suite == "ultra":
        from mindsetbench.models.case import Case

        for row in rows:
            c = Case.model_validate(row)
            for cond in ("target-only", "with-source", "with-lure", "with-both"):
                g = grade_response(c.gold_view(), outputs[c.id, cond])
                scores[cond][c.schema_id].append(g.correct)
                copies[cond].append(g.matched_copy_probe)
    else:
        for r in rows:
            for cond in ("alone", "source", "foil"):
                answer = outputs[r["key"], cond]
                hit = lenses.correct(r["target"]["answer"], answer)
                scores[cond][r["pair"]].append(hit)
                families[r["schema"]][cond].append(hit)
                copies[cond].append(lenses.correct(r["probe"], answer))
    report = {}
    for cond, pairs in scores.items():
        if not all(len(x) == 2 for x in pairs.values()):
            raise ValueError("incomplete pair")
        report[cond] = dict(
            accuracy=mean(v for vs in pairs.values() for v in vs),
            both=mean(all(vs) for vs in pairs.values()),
            pairs=len(pairs),
            probe_rate=mean(copies[cond]),
        )
    base, src = ("alone", "source") if suite == "paired" else ("target-only", "with-source")
    report["gain"] = report[src]["accuracy"] - report[base]["accuracy"]
    report["paired_gain"] = report[src]["both"] - report[base]["both"]
    if families:
        report["families"] = {f: {c: mean(v) for c, v in by.items()} for f, by in families.items()}
    return report


def plan(suites, models, repeats, paired=None):
    counts = {}
    for suite in suites:
        rows = dataset(suite, paired)
        extra = {"lenses": 4, "counterexamples": 3}.get(suite, 0)
        counts[suite] = len(list(first(suite, rows))) + extra * len(rows)
    return dict(per_model_repeat=counts, total=sum(counts.values()) * len(models) * repeats)


async def run(
    db_path,
    suites,
    models,
    provider,
    *,
    backend,
    limit,
    repeats=1,
    seed=42,
    tokens=1024,
    paired=None,
):
    if (
        min(limit, repeats, tokens) < 1
        or len(set(models)) != len(models)
        or len(set(suites)) != len(suites)
    ):
        raise ValueError("invalid budget or duplicate selection")
    data = {s: dataset(s, paired) for s in suites}
    meta = dict(
        backend=backend,
        models=models,
        repeats=repeats,
        seed=seed,
        tokens=tokens,
        suites={s: digest(rows) for s, rows in data.items()},
        protocol=1,
    )
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    try:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS run_config(id INTEGER PRIMARY KEY,config TEXT);
        CREATE TABLE IF NOT EXISTS observations(
          model TEXT,suite TEXT,sample INTEGER,item TEXT,arm TEXT,
          prompt_hash TEXT,prompt TEXT,response TEXT, PRIMARY KEY(model,suite,sample,item,arm));
        """)
        with db:
            db.execute("INSERT OR IGNORE INTO run_config VALUES(1,?)", (json.dumps(meta),))
        if json.loads(db.execute("SELECT config FROM run_config WHERE id=1").fetchone()[0]) != meta:
            raise ValueError("run configuration or dataset changed; choose a new database")
        calls = 0
        report = []
        summary = dict(backend=backend, results=report, complete=False)
        for model, suite, sample in product_runs(models, suites, repeats):
            rows = data[suite]
            outputs = {}
            usage = defaultdict(int)
            for stage in range(2 if suite in ("lenses", "counterexamples") else 1):
                jobs = list(first(suite, rows)) if not stage else second(rows, outputs, suite)
                Random(seed + sample + stage).shuffle(jobs)
                for j in jobs:
                    key = (model, suite, sample, j["id"], j["condition"])
                    sha = digest(j)
                    existing = db.execute(
                        "SELECT prompt_hash,response FROM observations WHERE model=? "
                        "AND suite=? AND sample=? AND item=? AND arm=?",
                        key,
                    ).fetchone()
                    if existing:
                        if existing[0] != sha:
                            raise ValueError("prompt drift")
                        response = json.loads(existing[1])
                    else:
                        if calls >= limit:
                            return dict(summary, new_calls=calls)
                        prompt = PromptArtifact(
                            case_id=j["id"],
                            condition=Condition.TARGET_ONLY,
                            system=j["system"],
                            user=j["text"],
                            template_version="unified-1",
                            prompt_sha256=sha,
                            metadata={"arm": j["condition"]},
                        )
                        request = ModelRequest(
                            model=model,
                            prompt=prompt,
                            max_output_tokens=tokens,
                            temperature=0,
                            seed=seed + sample,
                            metadata={"sample_index": sample},
                        )
                        calls += 1
                        response = (await provider.generate(request)).model_dump(mode="json")
                        with db:
                            db.execute(
                                "INSERT INTO observations VALUES(?,?,?,?,?,?,?,?)",
                                (
                                    *key,
                                    sha,
                                    json.dumps(j, ensure_ascii=False),
                                    json.dumps(response, ensure_ascii=False),
                                ),
                            )
                    for field in ("input_tokens", "output_tokens", "latency_ms"):
                        usage[field] += response.get(field) or 0
                    usage["missing_usage"] += int(
                        response.get("input_tokens") is None
                        or response.get("output_tokens") is None
                    )
                    usage["truncated"] += int(response.get("finish_reason") == "length")
                    outputs[j["id"], j["condition"]] = response["text"].strip()
                if suite == "lenses" and not stage:
                    invalid = [
                        k for (k, _), v in outputs.items() if v not in lenses.LETTERS or len(v) != 1
                    ]
                    if invalid:
                        report.append(
                            dict(
                                model=model,
                                suite=suite,
                                sample=sample,
                                invalid_choices=invalid,
                                usage=dict(usage),
                            )
                        )
                        break
            else:
                result = summarize(suite, rows, outputs)
                report.append(
                    dict(model=model, suite=suite, sample=sample, metrics=result, usage=dict(usage))
                )
        return dict(summary, new_calls=calls, complete=all("metrics" in v for v in report))
    finally:
        db.close()


def product_runs(models, suites, repeats):
    for m in models:
        for s in suites:
            for n in range(repeats):
                yield m, s, n
