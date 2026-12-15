"""Independent finite-domain replay, including all co-optimal negative controls."""

import json
from itertools import permutations, product

from mindsetbench.data.loader import load_cases
from mindsetbench.data.validate import validate_difficulty_design
from mindsetbench.grading import grade_response
from mindsetbench.models.prompt import Condition
from mindsetbench.prompting.builders import build_prompt
from mindsetbench.verification.registry import verify_case
from mindsetbench.verification.transfer_worlds import IDS, ROOT, worlds


def alternate(w, foil):
    k = w["kind"]
    if k == "G":

        def bit(s, i):
            a, b, t = w["tests"][i]
            u, v = s[a], s[b]
            return int(
                [u + v >= t, u >= (t - v) / 2, v >= (t - u) / 2, abs(v - u) >= t - 6][w["mode"]]
            )

        x = [sum(a * b for a, b in zip(s, w["weights"], strict=False)) for s in w["states"]]
        for first in range(6):
            for left, right in product(set(range(6)) - {first}, repeat=2):
                if foil and left != right:
                    continue
                obs = []
                for s in w["states"]:
                    b = bit(s, first)
                    action = right if b else left
                    obs.append((b, bit(s, action)))
                ls = []
                for o in obs:
                    values = [v for v, sig in zip(x, obs, strict=False) if sig == o]
                    ls.append(
                        w["fees"][first]
                        + w["fees"][right if o[0] else left]
                        + max(values)
                        - min(values)
                    )
                yield (first, left, right), ls
    if k == "D":
        for t in range(5):
            for pair in product(range(4), repeat=2):
                ls = []
                for j, row in enumerate(w["signals"]):
                    act = pair[row[t]]
                    ls.append(
                        w["loss"][j][act]
                        + w["fees"][t]
                        + (0 if foil else w["damage"][t][act])
                        + (len(set(pair)) - 1) * w["surcharge"]
                    )
                yield (t, *pair), ls
    if k == "B":

        def play(s, p):
            pixels = list(f"{s:09b}")
            for j in p:
                op, m = w["ops"][j]
                if op == "R":
                    pixels = pixels[m:] + pixels[:m]
                else:
                    for i, b in enumerate(f"{m:09b}"):
                        if b == "1":
                            pixels[i] = {"C": "0", "S": "1", "X": str(1 - int(pixels[i]))}[op]
                for i, b in enumerate(f"{w['stuck']:09b}"):
                    if b == "1":
                        pixels[i] = "0"
            return 10 * sum(a != b for a, b in zip(pixels, f"{w['goal']:09b}", strict=False)) + sum(
                w["fees"][j] for j in p
            )

        for length in range(1, 5):
            for p in permutations(range(6), length):
                yield p, [play(s, p) for s in (w["initial"][:1] if foil else w["initial"])]
    if k == "H":

        def visit(p):
            if len(p) == 6:
                ls = []
                for row in w["times"]:
                    done = {}
                    prev = None
                    for j in p:
                        setup = (
                            0
                            if foil or prev is None or w["types"][prev] == w["types"][j]
                            else w["switch"]
                        )
                        done[j] = row[j] + max(w["release"][j], done.get(prev, 0) + setup)
                        prev = j
                    ls.append(
                        sum(
                            w["weights"][j] * (done[j] - w["due"][j])
                            for j in p
                            if done[j] > w["due"][j]
                        )
                    )
                yield p, ls
            for j in set(range(6)) - set(p):
                if all(a in p for a, b in w["edges"] if b == j):
                    yield from visit((*p, j))

        yield from visit(())
    if k == "J":
        raw = {
            p: [
                sum(x for i, site in enumerate(row) for j, x in enumerate(site) if j < p[i])
                for row in w["returns"]
            ]
            for p in product(range(6), repeat=4)
            if sum(p) == 8
        }
        caps = [max(col) for col in zip(*raw.values(), strict=False)]
        for p, row in raw.items():
            yield p, [(100 if foil else cap) - val for val, cap in zip(row, caps, strict=False)]


def test_transfer100():
    cases = load_cases(ROOT / "cases.jsonl")
    assert tuple(c.id for c in cases) == IDS
    assert len({c.target.problem for c in cases}) == 100
    assert not validate_difficulty_design(cases, require_metadata=True).issues

    def rank(v):
        return max(v), sum(v)

    ties = 0
    for c in cases:
        assert verify_case(c).passed
        assert c.target.evaluation.kind == "transfer-plan"
        w = worlds()[c.id]
        target = dict(alternate(w, False))
        foil = dict(alternate(w, True))
        for table, spec in [(target, c.target.answer), (foil, c.lure.answer)]:
            a = json.loads(spec.legacy_value())
            v = table[tuple(a["plan"])]
            assert (a["worst"], a["total"]) == rank(v) == min(map(rank, table.values()))
            assert v[a["scenario"]] == max(v)
        optimum = min(map(rank, target.values()))
        lure_best = min(map(rank, foil.values()))
        assert all(max(target[p]) > optimum[0] for p, v in foil.items() if rank(v) == lure_best)

        current = c.gold_view()

        def grade(a, gold=current):
            return grade_response(gold, "ANSWER: " + json.dumps(a))

        for p, v in target.items():
            if rank(v) == optimum:
                ties += 1
                assert grade(
                    dict(plan=p, worst=max(v), total=sum(v), scenario=v.index(max(v)))
                ).correct
        a = json.loads(c.target.answer.legacy_value())
        for update in [
            dict(total=a["total"] + 1),
            dict(scenario=-1),
            dict(plan=[True]),
            dict(plan=[]),
            dict(extra=1),
        ]:
            assert not grade({**a, **update}).correct
        copied = grade(json.loads(c.lure.answer.legacy_value()))
        assert not copied.correct and copied.matched_copy_probe
        for cond in (
            Condition.TARGET_ONLY,
            Condition.WITH_SOURCE,
            Condition.WITH_LURE,
            Condition.WITH_BOTH,
        ):
            prompt = build_prompt(c.prompt_view(), cond).user
            assert c.target.problem in prompt and c.target.answer.legacy_value() not in prompt
    assert ties > 100
