"""Reconstruct all decision tables from rendered tasks, without importing their generators."""

import ast
import re
from collections import Counter
from fractions import Fraction as F
from itertools import combinations, permutations, product


def parse(question):
    arrays = []
    start = depth = 0
    for j, c in enumerate(question):
        if c == "[":
            if not depth:
                start = j
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0 and question[start + 1] in "0123456789[(":
                arrays.append(ast.literal_eval(question[start : j + 1]))
    return arrays


def number(q, pattern):
    return int(re.search(pattern, q)[1])


def evaluate(f, q, data, p, a, b):
    if f == "cascade":
        edges, threshold, val, rent = data
        active = set(p)
        if a:
            for _ in range(7):
                for j in range(7):
                    links = {v for edge in edges if j in edge for v in edge if v != j}
                    if len(active & links) >= threshold[j]:
                        active.add(j)
        return sum(val[j] - (rent[j] if b and j in p else 0) for j in active)
    if f == "coverage":
        groups, val, harm = data
        counts = Counter(t for j in p for t in groups[j])
        return sum(val[t] * (1 if a else n) for t, n in counts.items()) - b * sum(
            harm[j] for j in p
        )
    if f == "cache":
        trace, fees, loss = data
        ages = {}
        cost = b * loss[p[0] - 1]
        for t, item in enumerate(trace):
            if item == p[0]:
                continue
            if item not in ages:
                if len(ages) == 2:
                    del ages[min(ages, key=ages.get)]
                cost += fees[item - 1]
                ages[item] = t
            elif a:
                ages[item] = t
        return cost
    if f == "evidence":
        ratios, reports, rev, fees = data
        j = p[0]
        prob = F(1, number(q, r"1:(\d+)") + 1)
        for src in dict.fromkeys(reports[j]) if a else reports[j]:
            prob = prob * ratios[src] / (prob * ratios[src] + 1 - prob)
        return prob * rev[j] - b * fees[j]
    if f == "calibration":
        mix = number(q, r"每千次有(\d+)") if a else 500
        price = number(q, r"漏报每次损失(\d+)") if b else 1
        return sum(
            F(n, 100) * (price * m + err)
            for n, (m, err) in zip([mix, 1000 - mix], data[0][p[0]], strict=True)
        )
    if f == "inventory":
        demand, orders = data
        stock = number(q, r"初始库存(\d+)")
        pen = number(q, r"每缺一件罚(\d+)") if b else 1
        short = storage = 0
        for t in range(1, 7):
            net = stock + sum(orders[p[0]][: t - a]) - sum(demand[:t])
            short = max(short, -net)
            storage += net + short
        return short * pen + storage
    if f == "audience":
        weights, table = data
        if b and sorted(p) != list(range(5)):
            return None
        return sum(row[x] * (w if a else 1) for row, x, w in zip(table, p, weights, strict=True))
    if f == "sequence":
        base = number(q, r"初始预期(\d+)")
        w = number(q, r"负差乘(\d+)") if b else 1
        k = number(q, r"差距的1/(\d+)")
        decay = F(k - 1, k) if a else F(1)
        series = [x for j, x in enumerate(data[0]) if j not in p]
        s = 0
        for j, x in enumerate(series):
            estimate = base * decay**j + sum(
                (1 - decay) * decay ** (j - t - 1) * series[t] for t in range(j)
            )
            s += min(x - estimate, w * (x - estimate))
        return s
    if f == "portfolio":
        gross, cost = data
        values = [v[p[0]] for v in gross]
        return (min(values) if a else F(sum(values), 4)) - b * cost[p[0]]
    if f == "geometry":
        vectors, fees = data
        x, y = vectors[p[0]]
        s, t = vectors[p[1]]
        return (
            x * x + y * y + s * s + t * t + 2 * a * (x * s + y * t) + b * (fees[p[0]] + fees[p[1]])
        )
    if f == "scheduling":
        edges, dur, due, types = data
        if a and any(p.index(u) > p.index(v) for u, v in edges):
            return None
        setup = number(q, r"先花(\d+)切换") * b
        return sum(
            max(
                0,
                sum(dur[j] for j in p[: i + 1])
                + setup * sum(types[p[h]] != types[p[h + 1]] for h in range(i))
                - due[x],
            )
            for i, x in enumerate(p)
        )
    if f == "archive":
        clauses, fees, values = data
        live = [j not in p for j in range(6)]
        return sum(
            g
            for (x, y, z), g in zip(clauses, values, strict=True)
            if live[x] and live[y] and not (a and live[z])
        ) - b * sum(fees[j] for j in p)
    raise ValueError(f)


def audit(row):
    f = row["family"]
    q = row["problem"]
    data = parse(q)

    def actions():
        if f == "scheduling":
            return permutations(range(6))
        if f == "audience":
            return product(range(5), repeat=5)
        if f in ("inventory", "calibration", "evidence", "cache", "portfolio"):
            return [(j + int(f == "cache"),) for j in range(7 if f == "portfolio" else 6)]
        return combinations(range(6 if f in ("sequence", "archive") else 7), 2)

    sign = -1 if f in ("cache", "geometry", "inventory", "scheduling", "calibration") else 1
    tables = []
    for a, b in [(True, True), (False, True), (True, False)]:
        scores = {}
        for p in actions():
            value = evaluate(f, q, data, p, a, b)
            if value is not None:
                scores["".join(map(str, p))] = value * sign
        tables.append(scores)
    complete = tables[0]
    best, second = sorted(complete, key=complete.get, reverse=True)[:2]
    expected = f"{best};{sign * complete[best]};{complete[best] - complete[second]}"
    if (
        row["answer"] != expected
        or len(complete) != row["options"]
        or complete[best] == complete[second]
    ):
        raise ValueError((f, expected, row["answer"]))
    winners = []
    for probe, tab in zip(row["probes"], tables[1:], strict=True):
        optimum = max(tab.values())
        plans = {p for p, v in tab.items() if v == optimum}
        if plans != set(probe["plans"]) or best in plans:
            raise ValueError((f, probe))
        winners.append(plans)
    if winners[0] & winners[1]:
        raise ValueError("indistinguishable shortcuts")
