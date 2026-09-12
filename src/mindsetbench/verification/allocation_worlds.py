"""Joint partial identification and three-action minimax regret, using exact rationals.

The two populations are synthetic. No observational independence is assumed.
An adversarial mixture is an optimality certificate, not a population prior.
"""

from copy import deepcopy
from fractions import Fraction as F
from functools import cache
from itertools import combinations

from mindsetbench.verification.depth_worlds import MARGINS, causal_feasible, group_worlds

ACTIONS = ("NONE", "NORTH", "SOUTH")


def allocation_contract(variant):
    transport = variant == "frontier"
    return (
        "市议会要决定下一年度住房辅导的覆盖地区。以下均是虚构试点数据。"
        "北区和南区各观察二十户；各有十户自行报名、十户未报名。"
        "北区未报名者三户成功、报名者七户成功；南区分别为六户和四户。"
        "成功指一年后住所稳定。每户有固定二元潜在结果 Y0、Y1，实际只看到报名状态对应的一项，"
        "不存在随机报名或独立性保证。北区没有参加后变差者，南区没有这项保证。"
        "独立核查确认，两区四十户中恰好八户是参加会从失败变成功的人，但不知道其地区和实际报名状态。"
        "一个相容世界必须给出两区各自的未报名行与报名行，每行四个非负整数依次表示"
        "(Y0,Y1) 为 00、01、10、11 的户数；必须满足全部观测和核查。"
        "下一批住户在各区内部保持试点中四种潜在类型的比例；这是明确给定的外推假设，"
        "不保证两区比例相同，也不能把试点成功率差当成政策效果。"
        + (
            "下一批北区占总人口四分之一，南区占四分之三。北区推广的固定成本折合全市每户 0.03，"
            "南区为 0.06。"
            if transport
            else "下一批北区和南区人口各占一半。任一区推广的固定成本折合全市每户 0.05。"
        )
        + "经费只允许三个互斥行动：NONE 不推广、NORTH 仅北区推广、SOUTH 仅南区推广。"
        "以全市每户新增成功数减固定成本为收益；不推广收益零，未覆盖区不发生额外效果。"
        "允许在看到任何新数据前按概率抽签选择一个行动，抽签独立于真实世界。"
        "在每个相容世界内，比较你的期望收益与知道这个世界、可从同样三个行动中挑最优行动者的收益差。"
        "要求最小化所有相容世界中的最大差额，不能把北区效果下界与南区效果上界任意拼成一个不存在的世界。"
        "请提交最优随机政策、其最大差额，并给出一至三个相容世界及非负混合权重作为下界证书："
        "权重之和为一，在这组世界的加权平均下，三个纯行动各自相对知情者的收益差都不小于你报告的最大差额。"
        "这证明任何随机政策都不能更好；你的政策还须在全部相容世界达到这一上界。"
        "证书权重只是证明工具，不代表相信世界按这个分布发生。"
    )


def action_values(world, variant):
    effects = [F(sum(row[1] - row[2] for row in group), 20) for group in world]
    weights, costs = (
        ((F(1, 4), F(3, 4)), (F(3, 100), F(3, 50)))
        if variant == "frontier"
        else ((F(1, 2), F(1, 2)), (F(1, 20), F(1, 20)))
    )
    return (F(0), *(w * e - c for w, e, c in zip(weights, effects, costs, strict=True)))


def loss_vector(world, variant):
    values = action_values(world, variant)
    return tuple(max(values) - x for x in values)


@cache
def joint_worlds():
    # Compress only identical per-group causal effects, retaining a full witness.
    second = {}
    for group in group_worlds(MARGINS["frontier"][1]):
        second.setdefault(group[0][1] + group[1][1], []).append(group)
    worlds = {}
    for north in group_worlds(MARGINS["frontier"][0]):
        if north[0][2] + north[1][2]:
            continue
        for south in second.get(8 - north[0][1] - north[1][1], []):
            world = (north, south)
            effects = tuple(sum(r[1] - r[2] for r in g) for g in world)
            worlds.setdefault(effects, world)
    return tuple(worlds.values())


def solve_unique(rows, rhs, n):
    """Small exact rectangular system; return None if inconsistent or rank deficient."""
    matrix = [[F(x) for x in row] + [F(b)] for row, b in zip(rows, rhs, strict=True)]
    pivots = []
    for col in range(n):
        pivot = next((i for i in range(len(pivots), len(matrix)) if matrix[i][col]), None)
        if pivot is None:
            continue
        row_index = len(pivots)
        matrix[row_index], matrix[pivot] = matrix[pivot], matrix[row_index]
        factor = matrix[row_index][col]
        matrix[row_index] = [x / factor for x in matrix[row_index]]
        for i, row in enumerate(matrix):
            if i != row_index and row[col]:
                factor = row[col]
                matrix[i] = [x - factor * y for x, y in zip(row, matrix[row_index], strict=True)]
        pivots.append(col)
    if len(pivots) != n or any(not any(row[:n]) and row[n] for row in matrix):
        return None
    result = [F(0)] * n
    for row, col in zip(matrix, pivots, strict=False):
        result[col] = row[n]
    return tuple(result)


@cache
def allocation_oracle(variant):
    unique = {loss_vector(w, variant): w for w in joint_worlds()}
    # Keep the maximal adversarial loss vectors; domination preserves every policy.
    losses = [
        row
        for row in unique
        if not any(
            other != row and all(a >= b for a, b in zip(other, row, strict=True))
            for other in unique
        )
    ]
    # Variables p_NORTH, p_SOUTH, regret; p_NONE = 1 - the other probabilities.
    planes = [(F(1), F(0), F(0)), (F(0), F(1), F(0)), (F(1), F(1), F(0))]
    rhs = [F(0), F(0), F(1)]
    planes += [(row[1] - row[0], row[2] - row[0], F(-1)) for row in losses]
    rhs += [-row[0] for row in losses]
    best = None
    for indices in combinations(range(len(planes)), 3):
        solution = solve_unique([planes[i] for i in indices], [rhs[i] for i in indices], 3)
        if solution is None:
            continue
        pn, ps, regret = solution
        policy = (1 - pn - ps, pn, ps)
        if min(policy) < 0 or regret < 0:
            continue
        if any(sum(p * x for p, x in zip(policy, row, strict=True)) > regret for row in losses):
            continue
        if best is None or regret < best[0]:
            best = (regret, policy)
    assert best is not None
    regret, policy = best
    binding = [
        row for row in losses if sum(p * x for p, x in zip(policy, row, strict=True)) == regret
    ]
    for size in range(1, 4):
        for support in combinations(binding, size):
            # A dual vertex may make an unused pure action tight. Using only the
            # primal support misses valid degenerate equilibria (e.g. pure NONE).
            for columns in combinations(range(3), size - 1):
                weights = solve_unique(
                    [[F(1)] * size] + [[row[i] for row in support] for i in columns],
                    [F(1)] + [regret] * len(columns),
                    size,
                )
                if weights is None or min(weights) < 0:
                    continue
                if any(
                    sum(w * row[i] for w, row in zip(weights, support, strict=True)) < regret
                    for i in range(3)
                ):
                    continue
                certificate = [
                    {"weight": str(weight), "world": unique[row]}
                    for weight, row in zip(weights, support, strict=True)
                    if weight
                ]
                return regret, policy, certificate
    raise AssertionError("no matching dual certificate")


def allocation_reference(variant):
    regret, policy, certificate = allocation_oracle(variant)
    return {
        "policy": {action: str(p) for action, p in zip(ACTIONS, policy, strict=True)},
        "regret": str(regret),
        "adversary": deepcopy(certificate),
    }


def allocation_assess(value, variant, number, near):
    criteria = (
        "legal-policy",
        "compatible-adversary",
        "regret-upper-bound",
        "minimax-policy",
        "matching-lower-certificate",
    )
    passed = dict.fromkeys(criteria, False)
    metrics = {"feasible": 0.0}
    if set(value) != {"policy", "regret", "adversary"}:
        raise ValueError("expected policy, regret and adversary")
    policy = value["policy"]
    if not isinstance(policy, dict) or set(policy) != set(ACTIONS):
        raise ValueError("policy requires NONE, NORTH, SOUTH")
    probabilities = tuple(number(policy[a]) for a in ACTIONS)
    regret = number(value["regret"])
    if (
        min(probabilities) < 0
        or max(probabilities) > 1
        or not near(sum(probabilities), 1)
        or regret < 0
    ):
        raise ValueError("invalid probabilities or regret")
    # Decimal rounding tolerance must not enable a probability mass exploit.
    probabilities = tuple(p / sum(probabilities) for p in probabilities)
    passed["legal-policy"] = True
    actual = max(
        sum(p * loss for p, loss in zip(probabilities, loss_vector(w, variant), strict=True))
        for w in joint_worlds()
    )
    best = allocation_oracle(variant)[0]
    passed["regret-upper-bound"] = near(regret, actual)
    passed["minimax-policy"] = near(actual, best)
    metrics.update(
        feasible=1.0,
        policy_regret=float(actual),
        oracle_regret=float(best),
        excess_regret=float(actual - best),
    )
    adversary = value["adversary"]
    if not isinstance(adversary, list) or not 1 <= len(adversary) <= 3:
        return passed, metrics
    weights, losses = [], []
    for entry in adversary:
        if not isinstance(entry, dict) or set(entry) != {"weight", "world"}:
            return passed, metrics
        weight = number(entry["weight"])
        if weight < 0 or not causal_feasible(entry["world"], "frontier"):
            return passed, metrics
        weights.append(weight)
        losses.append(loss_vector(entry["world"], variant))
    if not near(sum(weights), 1):
        return passed, metrics
    weights = [w / sum(weights) for w in weights]
    passed["compatible-adversary"] = True
    lower = min(sum(w * row[i] for w, row in zip(weights, losses, strict=True)) for i in range(3))
    passed["matching-lower-certificate"] = near(lower, regret) and near(lower, actual)
    metrics["certificate_lower_bound"] = float(lower)
    metrics["duality_gap"] = float(actual - lower)
    return passed, metrics
