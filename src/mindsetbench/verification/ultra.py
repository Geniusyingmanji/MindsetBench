"""Independent recomputation of Ultra pilot targets from the stated constraints."""

from fractions import Fraction as F
from itertools import combinations, permutations, product

from mindsetbench.verification.base import VerificationCheck, VerificationResult
from mindsetbench.verification.registry import register


def pack(*parts):
    return ";".join(map(str, parts))


def solve(i, changed):
    if i == 1:
        # Witnesses can share an ancestor. Condition on that ancestor, not on copies.
        def likelihood(p):
            joint = F(0)
            for source in (0, 1):
                prior = p if source else 1 - p
                b = p if changed else (F(9, 10) if source else F(1, 10))
                joint += prior * source * b
            return joint

        yes, no = likelihood(F(4, 5)), likelihood(F(1, 5))
        return pack(yes / no, yes / (yes + 3 * no))
    if i == 2:
        # Each test partitions manuscripts; all cross-treatment pairs must separate.
        sets = ["ABC", "ADE", "AB", "BEF", "ACF"]
        target = "ABC" if changed else "AC"
        plans = []
        for n in range(1, 6):
            for tests in combinations(range(5), n):
                if all(
                    any((a in sets[j]) != (b in sets[j]) for j in tests)
                    for a in target
                    for b in "ABCDEF"
                    if b not in target
                ):
                    plans.append(
                        (sum([4, 2, 3, 2, 2][j] for j in tests), "".join(str(j + 1) for j in tests))
                    )
        fee, ids = min(plans)
        return pack(fee, ids, sum(x == fee for x, _ in plans))
    if i == 3:
        # Feasible image positions under independent vs common zero-point error.
        points = []
        for x in range(31):
            for u, v in product(range(-2, 3), repeat=2):
                if (changed or u == v) and (x + u) // 4 == 3 and (2 * x + v) // 5 == 6:
                    points.append(x)
        return pack(min(points), max(points), len(set(points)))
    if i == 4:
        # Every legal purchase is assessed against every possible visitor mix.
        plans = []
        for a, b in product(range(9), repeat=2):
            if 2 * a + 3 * b > 14:
                continue
            counts = [
                min(4 * a, x) + min(5 * b, 24 - x)
                for x in ([10, 14, 18] if not changed else [5, 10, 14, 18])
            ]
            plans.append((-min(counts), 2 * a + 3 * b, a, b))
        neg, _, a, b = min(plans)
        return pack(a, b, -neg)
    if i == 5:
        # Rhythmic equivalence on a periodic score with or without a fixed accent.
        patterns = set()
        for ix in combinations(range(12), 4):
            if any((j + 1) % 12 in ix for j in ix):
                continue
            s = "".join("1" if j in ix else "0" for j in range(12))
            patterns.add(min((s + s)[j : j + 12] for j in range(0, 12, 3 if changed else 1)))
        return pack(len(patterns), sum(s[:6] == s[6:] for s in patterns))
    if i == 6:
        # All feasible demographic tables, not just the response sample.
        vals = []
        for x, y in product(range(21), range(31)):
            if x + y == 24 and (not changed or 2 * x >= y):
                vals.append(2 * (28 + x) + (19 + y))
        return pack(min(vals), max(vals))
    if i == 7:
        # Edition dependencies: the exceptional rule concerns the immediate context.
        allowed = []
        for seq in permutations("ABCDEF"):
            pos = seq.index
            if not all(pos(a) < pos(b) for a, b in ["AD", "BE", "CF", "DF"]):
                continue
            if pos("B") < pos("D") if changed else pos("B") + 1 == pos("D"):
                continue
            allowed.append("".join(seq))
        return pack(len(allowed), allowed[(len(allowed) - 1) // 2])
    if i == 8:
        # Enumerate contingent contracts instead of assuming a single forced follow-up.
        p = F(2, 5)
        choices = []
        for green, red in product([0, 1], repeat=2):
            if changed and green != red:
                continue
            value = -8
            for prior, g, net in [(p, F(3, 4), 70), (1 - p, F(1, 4), -40)]:
                value += prior * (green * g + red * (1 - g)) * net
            choices.append((value, green, red))
        value = max(choices)[0]
        return pack("BUY" if value > 4 else "SKIP", value, max(value, 4))
    raise ValueError(i)


def verify(case):
    _, num, side = case.id.split("-")
    i = int(num)
    a = case.target.answer.legacy_value()
    expected = solve(i, side == "B")
    checks = [
        VerificationCheck(name="target-replay", actual=a, expected=expected, passed=a == expected)
    ]
    return VerificationResult(case_id=case.id, checks=checks, verifier="ultra-v1")


for number, version in product(range(1, 9), "AB"):
    register(f"UF-{number:02}-{version}")(verify)
