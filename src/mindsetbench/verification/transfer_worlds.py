"""Closed plan languages for the transfer100 development suite. No user code runs."""

import json
from functools import lru_cache
from itertools import permutations, product
from pathlib import Path

IDS = tuple(f"T100-{k}-{j:02}" for k in "GDBHJ" for j in range(1, 21))
CRITERIA = ("legal", "worst-witness", "cost-report", "optimal-worst", "optimal-total")
ROOT = Path(__file__).resolve().parents[3] / "data" / "transfer100"


@lru_cache(maxsize=1)
def worlds():
    return json.loads((ROOT / "worlds.json").read_text(encoding="utf8"))


def plans(w):
    k = w["kind"]
    if k == "G":
        for a, b, c in product(range(6), repeat=3):
            if a not in (b, c):
                yield (a, b, c)
    elif k == "D":
        for t in range(5):
            for u, v in product(range(4), repeat=2):
                yield (t, u, v)
    elif k == "B":
        for n in range(1, 5):
            yield from permutations(range(6), n)
    elif k == "H":
        for p in permutations(range(6)):
            if all(p.index(a) < p.index(b) for a, b in w["edges"]):
                yield p
    else:
        for a, b, c in product(range(9), repeat=3):
            d = 8 - a - b - c
            if 0 <= d and max(a, b, c, d) <= 5:
                yield (a, b, c, d)


def costs(w, p):
    k = w["kind"]
    if k == "G":
        # The auditor sees only the two reported bits, not the hidden stratum counts.
        groups = {}
        for j, row in enumerate(w["signals"]):
            r = row[p[0]]
            groups.setdefault((r, row[p[1 + r]]), []).append(j)
        loss = [0] * len(w["values"])
        for (r, _), ids in groups.items():
            vals = [w["values"][j] for j in ids]
            for j in ids:
                loss[j] = max(vals) - min(vals) + w["fees"][p[0]] + w["fees"][p[1 + r]]
        return loss
    if k == "D":
        t = p[0]
        return [
            w["fees"][t]
            + w["loss"][j][p[1 + obs[t]]]
            + w["damage"][t][p[1 + obs[t]]]
            + w["surcharge"] * (p[1] != p[2])
            for j, obs in enumerate(w["signals"])
        ]
    if k == "B":
        losses = []
        for x in w["initial"]:
            for op in p:
                code, mask = w["ops"][op]
                if code == "X":
                    x ^= mask
                elif code == "S":
                    x |= mask
                elif code == "C":
                    x &= ~mask
                else:
                    x = ((x << mask) | (x >> (9 - mask))) & 511
                x &= ~w["stuck"]
            losses.append((x ^ w["goal"]).bit_count() * 10 + sum(w["fees"][j] for j in p))
        return losses
    if k == "H":
        loss = []
        for row in w["times"]:
            clock = total = 0
            for i, j in enumerate(p):
                if i and w["types"][p[i - 1]] != w["types"][j]:
                    clock += w["switch"]
                clock = max(clock, w["release"][j]) + row[j]
                total += max(0, clock - w["due"][j]) * w["weights"][j]
            loss.append(total)
        return loss
    return [
        cap - sum(sum(row[i][:n]) for i, n in enumerate(p))
        for row, cap in zip(w["returns"], w["caps"], strict=True)
    ]


def witness(p, loss):
    return dict(plan=list(p), worst=max(loss), total=sum(loss), scenario=loss.index(max(loss)))


def solve(w):
    table = {p: costs(w, p) for p in plans(w)}
    p = min(table, key=lambda x: (max(table[x]), sum(table[x])))
    return witness(p, table[p])


@lru_cache(maxsize=100)
def optimum(case_id):
    return solve(worlds()[case_id])


def assess(case_id, value):
    w = worlds()[case_id]
    passed = dict.fromkeys(CRITERIA, False)
    if set(value) != {"plan", "worst", "total", "scenario"} or not isinstance(value["plan"], list):
        raise ValueError("expected plan, worst, total, scenario")
    if any(
        type(x) is not int
        for x in [*value["plan"], value["worst"], value["total"], value["scenario"]]
    ):
        raise ValueError("only JSON integers permitted")
    p = tuple(value["plan"])
    if p not in plans(w):
        return passed, {"feasible": 0.0}
    loss = costs(w, p)
    i = value["scenario"]
    best = optimum(case_id)
    passed["legal"] = True
    passed["worst-witness"] = 0 <= i < len(loss) and loss[i] == max(loss)
    passed["cost-report"] = (value["worst"], value["total"]) == (max(loss), sum(loss))
    passed["optimal-worst"] = max(loss) == best["worst"]
    passed["optimal-total"] = passed["optimal-worst"] and sum(loss) == best["total"]
    return passed, dict(
        feasible=1.0, worst=max(loss), total=sum(loss), excess_worst=max(loss) - best["worst"]
    )
