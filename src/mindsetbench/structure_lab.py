"""Counterbalanced in-context rule induction. No model or network dependencies."""

import json
from itertools import permutations
from random import Random
from statistics import mean

TOKENS = "KLMN"
WORLDS = tuple(permutations(range(4)))
CONDS = ("none", "partial", "sufficient", "learn", "switch", "irrelevant")


def transform(seq, program, world):
    for token in program:
        op = world[TOKENS.index(token)]
        seq = (seq[::-1], seq[1:] + seq[:1], seq[1] + seq[0] + seq[2:], seq[::2] + seq[1::2])[op]
    return seq


def infer(demos, question):
    valid = [w for w in WORLDS if all(transform(s, p, w) == r for s, p, r in demos)]
    if not valid:
        raise ValueError("contradictory evidence")
    outcomes = {transform(*question, w) for w in valid}
    return (next(iter(outcomes)) if len(outcomes) == 1 else "?"), len(valid)


def design(seed=113):
    rng = Random(seed)
    records = []
    # Each of the 24 possible dictionaries is the actual rule once.
    for idx, world in enumerate(rng.sample(WORLDS, len(WORLDS))):
        for _ in range(1000):
            a, b, c, d = rng.sample(TOKENS, 4)
            program = rng.choice(
                [a + b + a, b + a + b, a + a + b, b + b + a, a + b + b + a, b + a + a + b]
            )
            target = ("".join(rng.sample("ABCDEFGH", 8)), program)

            def changed(u, v, w=world):
                m = list(w)
                i, j = TOKENS.index(u), TOKENS.index(v)
                m[i], m[j] = m[j], m[i]
                return tuple(m)

            altered = changed(a, b)
            unrelated = changed(c, d)
            if transform(*target, world) == transform(*target, altered):
                continue
            # Neither singly executing a command nor ignoring order should solve both.
            if any(
                transform(*target, w) in {target[0], *(transform(target[0], x, w) for x in TOKENS)}
                for w in (world, altered)
            ):
                continue
            demos = []
            for _ in range(3):
                demos.append("".join(rng.sample("RSTUVW", 6)))
            letters = rng.sample([a, b, c], 3)
            pairs = list(zip(demos, letters, strict=True))
            # Equal example count: the partial condition repeats a known irrelevant operation.
            partial = list(zip(demos, [c, d, c], strict=True))
            partial_demos = [(s, p, transform(s, p, world)) for s, p in partial]
            if infer(partial_demos, target)[0] != "?":
                continue
            break
        else:
            raise RuntimeError("no discriminative program")
        for cond, assignment in zip(
            CONDS, [world, world, world, world, altered, unrelated], strict=True
        ):
            inputs = {
                "none": [],
                "partial": partial,
                "sufficient": list(zip(demos, [a, b, a], strict=True)),
            }.get(cond, pairs)
            examples = [(s, p, transform(s, p, assignment)) for s, p in inputs]
            gold, count = infer(examples, target)
            prompt = (
                "每个任务独立。K、L、M、N与四种变换一一对应，顺序未知：整串反转；循环左移一位；只交换前两位；先取奇数位再取偶数位并拼接（从1起，各组保持原顺序）。依次从左至右执行指令。\n"
                + "".join(f"{s} / {p} → {r}\n" for s, p, r in examples)
                + f"输入 {target[0]}，指令 {target[1]}。"
                + "若所有与记录相容的字典都给出同一输出，只答该字符串；否则只答半角问号。"
            )
            records.append(
                dict(
                    group=idx,
                    condition=cond,
                    question=target,
                    examples=examples,
                    answer=gold,
                    possible=count,
                    prompt=prompt,
                )
            )
    rng.shuffle(records)
    for j, r in enumerate(records, 1):
        r["key"] = f"R{j:03}"
    return records


def evaluate(records, results):
    values = {}
    for r in results:
        if r["key"] in values or not isinstance(r["answer"], str):
            raise ValueError("duplicate key or invalid output")
        values[r["key"]] = r["answer"].strip()
    if values.keys() != {r["key"] for r in records}:
        raise ValueError("missing or unexpected response IDs")
    groups = {}
    for r in records:
        groups.setdefault(r["group"], {})[r["condition"]] = values[r["key"]] == r["answer"]
    rates = {name: mean(g[name] for g in groups.values()) for name in CONDS}
    for name, required in [
        ("evidence_boundary", ["partial", "sufficient"]),
        ("respond_to_change", ["learn", "switch"]),
        ("resist_distraction", ["learn", "irrelevant"]),
        ("all_six", CONDS),
    ]:
        rates[name] = mean(all(g[c] for c in required) for g in groups.values())
    return rates


def lines(rows):
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
