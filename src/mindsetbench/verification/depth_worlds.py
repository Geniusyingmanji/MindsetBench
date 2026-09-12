"""Finite worlds with open certificates, exact oracles and public contracts.

The public contract and executable world share constants to prevent annotation
drift. These are synthetic modeling tasks, not claims about real institutions.
No submitted code is executed. Policies are a small, bounded declarative language.
"""

from __future__ import annotations

from fractions import Fraction
from functools import cache
from itertools import combinations, product
from typing import Any

# Cultural consortium: locks cannot override the external closure order.
NODES = tuple("ABCDEFGHIJKL")
EDGES = tuple(
    pair.split("-")
    for pair in (
        "A-H A-I A-J B-D B-E B-G B-L C-E C-G C-H C-I C-J D-F E-F F-H G-I G-L I-J I-K J-L K-L"
    ).split()
)
THRESHOLDS = dict(zip(NODES, (1, 1, 1, 1, 1, 1, 1, 3, 3, 3, 2, 2), strict=True))
SHOCKS = (frozenset("AF"), frozenset("EH"), frozenset("DF"))
LOCK_COSTS = dict(zip(NODES, (1, 3, 3, 1, 2, 1, 2, 2, 2, 2, 1, 2), strict=True))


def cascade_contract(variant: str) -> str:
    links = "、".join("–".join(pair) for pair in EDGES)
    rules = "；".join(f"{node} 看见 {value} 家退出就退出" for node, value in THRESHOLDS.items())
    shocks = "；".join(f"S{i} 强制关闭 {'、'.join(sorted(s))}" for i, s in enumerate(SHOCKS, 1))
    common = (
        f"十二家文化机构 A–L 联办巡展，双向合作名录是：{links}。未直接合作的消息不计入。"
        f"内部备忘录写道：{rules}。每天同时查看此前已退出的合作伙伴；达到自己的条件就退出，退出后不返回。"
        f"开幕前会出现且只会出现以下一道关闭令：{shocks}。基金会事前购买留展承诺，"
        "承诺使该机构不因伙伴退出而主动退展，但不能对抗关闭令；被强制关闭者即使已购买承诺仍退出，且仍计入伙伴的观察。"
        "关闭令中的机构先退出，然后每天更新，直到没有新退出。你只提交一个事前购买名单，不可按实际关闭令重新购买。"
    )
    if variant == "base":
        return (
            common + "每家承诺费用相同，最多买两家。先使三种情景中最多退出的家数最少；"
            "若相同，再使三种情景退出家数之和最少。"
        )
    costs = "、".join(f"{n}:{c}" for n, c in LOCK_COSTS.items())
    return common + (
        f"费用清单为 {costs}，总预算 6，不必花完。另有一封未署名邮件："
        "H、I、J 中至多一家其实看到两家退出就会退出；"
        "也可能三家的备忘录都准确。购买之前不知道是哪种。把四种备忘录解释与三道关闭令组合，"
        "形成十二种情景。先使十二种情景中最多退出的家数最少；若相同，再使十二种情景退出家数之和最少。"
        "相同退出集合在不同情景出现仍分别计入总和。"
    )


def cascade_scenarios(variant: str):
    return tuple(product(SHOCKS, (None,) if variant == "base" else (None, "H", "I", "J")))


def cascade_final(locked: frozenset[str], shock: frozenset[str], fragile: str | None):
    adjacency = {n: set() for n in NODES}
    for a, b in EDGES:
        adjacency[a].add(b)
        adjacency[b].add(a)
    gone = set(shock)
    while True:
        new = {
            n
            for n in NODES
            if n not in gone
            and n not in locked
            and len(adjacency[n] & gone) >= (2 if n == fragile else THRESHOLDS[n])
        }
        if not new:
            return frozenset(gone)
        gone.update(new)


def cascade_score(locked: frozenset[str], variant: str) -> tuple[int, int]:
    counts = [len(cascade_final(locked, s, f)) for s, f in cascade_scenarios(variant)]
    return max(counts), sum(counts)


def lock_feasible(locked: frozenset[str], variant: str) -> bool:
    return locked <= set(NODES) and (
        len(locked) <= 2 if variant == "base" else sum(LOCK_COSTS[n] for n in locked) <= 6
    )


@cache
def cascade_oracle(variant: str):
    scores = []
    for k in range(13):
        for choice in combinations(NODES, k):
            locked = frozenset(choice)
            if lock_feasible(locked, variant):
                scores.append((cascade_score(locked, variant), choice))
    best = min(score for score, _ in scores)
    return best, tuple(choice for score, choice in scores if score == best)


# One hidden restoration type stays fixed through the whole project. A diagnostic
# consumes volumes and can destroy a later test's signal without changing the type.
STATES = tuple("ABCDEFGH")
PAYOFFS = {
    "W": (13, 13, 12, 12, 5, 5, 5, 5),
    "X": (9, 10, 10, 9, 8, 8, 8, 8),
    "Y": (6, 6, 6, 6, 15, 14, 5, 5),
    "Z": (6, 6, 6, 6, 5, 5, 15, 14),
    "M": (8,) * 8,
}
# name -> sample cost, deterministic outcomes, subsequently unavailable tests
TESTS = {
    "FIBER": (1, ("RAG",) * 4 + ("PULP",) * 4, frozenset()),
    "SPECTRAL": (2, ("RED", "RED", "BLUE", "BLUE") * 2, frozenset({"FIBER"})),
    "WATERMARK": (1, ("YES", "NO") * 4, frozenset()),
    "XRF": (3, ("K1", "K2", "K3", "K4") * 2, frozenset({"FIBER"})),
}
PRIORS = ((9, 9, 37, 8, 60, 30, 2, 11), (53, 20, 50, 51, 27, 2, 4, 35))


def conservation_contract(variant: str) -> str:
    yields = "；".join(f"{name}：{'、'.join(map(str, row))}" for name, row in PAYOFFS.items())
    tests = []
    for name, (cost, outcomes, destroys) in TESTS.items():
        groups = {
            o: [s for s, reply in zip(STATES, outcomes, strict=True) if reply == o]
            for o in sorted(set(outcomes))
        }
        detail = "，".join(f"{o} 表示 {'/'.join(ss)}" for o, ss in groups.items())
        tests.append(
            f"{name} 消耗 {cost} 册，{detail}"
            + ("，处理会永久抹去尚未读出的纤维信号，之后不能再做 FIBER" if destroys else "")
        )
    text = (
        "某档案馆要修复十册同批遗稿，整批只可能属于 A–H 中一种材料类型，类型始终不变。"
        "主任要求最大化最终保存评分。你可以先做任意个可行的检测，也可以停止检测；停止后必须为所有剩余册统一选一种工艺，项目随即结束。"
        f"每册评分按 A–H 顺序列在工艺报价附件里：{yields}。评分无额外随机误差。"
        "检测册会损毁，评分为零；每项检测只能做一次，不改变未损毁册的材料类型，也不影响已获得的记录。"
        "可用检测为："
        + "；".join(tests)
        + "。检测回复准确，即使剩余类型已能预测回复也允许做检测并照常消耗册数。"
        "检测累计不得消耗超过十册；没有剩余册时仍须以一种工艺节点结束，得分为零。"
        "可以根据回复选择后续检测或停止。提交整棵策略树，必须覆盖每个在该路径仍可能出现的回复；不允许写不可能回复的分支。"
    )
    if variant == "base":
        return text + "八种材料事前等可能，目标为期望总分最大。"
    prior_text = "；".join("、".join(map(str, p)) for p in PRIORS)
    return text + (
        f"两位研究员给出了两种来源频数，按 A–H 顺序是：{prior_text}；"
        "各除以本行总数就是一种可能的事前分布。"
        "没有理由给两位研究员再分配概率。对手在项目开始前固定选用其中一种分布，随后按它抽取材料类型，"
        "中途不能换分布。请选择确定性的整棵策略树，使两种事前分布下的期望总分中的较小者最大。"
        "不得在每个回复后让对手重新选分布，也不得把两行频数简单相加视为已知的真实分布。"
    )


def policy_priors(variant: str):
    return ((1,) * 8,) if variant == "base" else PRIORS


def groups_for(states: tuple[int, ...], test: str):
    outcomes = TESTS[test][1]
    return {
        o: tuple(s for s in states if outcomes[s] == o)
        for o in sorted({outcomes[s] for s in states})
    }


def policy_vector(tree: dict, states=tuple(range(8)), remaining=10, available=tuple(TESTS)):
    """Validate every reachable branch and return payoff in each hidden state."""
    if not isinstance(tree, dict):
        raise ValueError("policy node must be an object")
    if set(tree) == {"treat"} and isinstance(tree["treat"], str) and tree["treat"] in PAYOFFS:
        return tuple(remaining * PAYOFFS[tree["treat"]][s] if s in states else 0 for s in range(8))
    if set(tree) != {"query", "branches"}:
        raise ValueError("node needs exactly treat, or query and branches")
    query, branches = tree["query"], tree["branches"]
    if not isinstance(query, str) or query not in available:
        raise ValueError("unknown, repeated or destroyed diagnostic")
    cost, _, destroys = TESTS[query]
    if cost > remaining or not isinstance(branches, dict):
        raise ValueError("sample budget exceeded or branches is not an object")
    groups = groups_for(states, query)
    if set(branches) != set(groups):
        raise ValueError("missing or impossible observation branch")
    next_available = tuple(t for t in available if t != query and t not in destroys)
    result = [0] * 8
    for outcome, sub_states in groups.items():
        vector = policy_vector(branches[outcome], sub_states, remaining - cost, next_available)
        result = [a + b for a, b in zip(result, vector, strict=True)]
    return tuple(result)


def _pareto(candidates):
    # Each coordinate is an unnormalised expectation under one fixed ROOT prior.
    # Dominance here is preserved under branch sums. Local minimax pruning is not.
    unique = {}
    for value, tree in candidates:
        unique.setdefault(value, tree)
    ordered = sorted(unique, reverse=True)
    kept = []
    for value in ordered:
        if not any(all(a >= b for a, b in zip(old, value, strict=True)) for old, _ in kept):
            kept.append((value, unique[value]))
    return kept


@cache
def policy_frontier(
    variant: str, states: tuple[int, ...], remaining: int, available: tuple[str, ...]
):
    priors = policy_priors(variant)
    candidates = [
        (tuple(remaining * sum(p[s] * row[s] for s in states) for p in priors), {"treat": action})
        for action, row in PAYOFFS.items()
    ]
    for query in available:
        cost, _, destroys = TESTS[query]
        if cost >= remaining:
            continue
        groups = groups_for(states, query)
        # A deterministic, uninformative test has no benefit and can only destroy
        # resources/options; skipping it cannot remove an optimal policy.
        if len(groups) == 1:
            continue
        next_available = tuple(t for t in available if t != query and t not in destroys)
        joined: list[tuple[tuple[int, ...], dict[str, Any]]] = [((0,) * len(priors), {})]
        for outcome, sub_states in groups.items():
            child = policy_frontier(variant, sub_states, remaining - cost, next_available)
            joined = _pareto(
                [
                    (
                        tuple(a + b for a, b in zip(left, right, strict=True)),
                        {**branches, outcome: tree},
                    )
                    for left, branches in joined
                    for right, tree in child
                ]
            )
        candidates.extend(
            (value, {"query": query, "branches": branches}) for value, branches in joined
        )
    return tuple(_pareto(candidates))


@cache
def policy_oracle(variant: str):
    frontier = policy_frontier(variant, tuple(range(8)), 10, tuple(TESTS))
    totals = [sum(p) for p in policy_priors(variant)]

    def objective(point):
        return min(Fraction(v, n) for v, n in zip(point[0], totals, strict=True))

    value, tree = max(frontier, key=objective)
    return objective((value, tree)), tree


def policy_expectations(tree: dict, variant: str):
    vector = policy_vector(tree)
    return tuple(
        Fraction(sum(a * b for a, b in zip(vector, prior, strict=True)), sum(prior))
        for prior in policy_priors(variant)
    )


# Causal modeling: rows enumerate (Y0,Y1) = 00,01,10,11 in the two observed arms.
# No random assignment, independence or monotonicity is assumed unless stated.
MARGINS = {"base": ((40, 10, 20, 30),), "frontier": ((7, 3, 3, 7), (4, 6, 6, 4))}


def causal_contract(variant: str) -> str:
    text = (
        "地方政府评估一项住房辅导服务。住户自行报名，成功指一年后有稳定住所。"
        "每人有两个固定的二元潜在结果：未参加时的 Y0 与参加时的 Y1；实际只看见报名决定对应的一个。"
        "报名没有随机化，也没有更多独立性或无伤害保证。把每个组拆成未报名 T0 和已报名 T1，"
        "每行四个非负整数依次表示 (Y0,Y1) 为 00、01、10、11 的人数；行和必须等于实际人数。"
    )
    observations = []
    for i, (c0, c1, t0, t1) in enumerate(MARGINS[variant], 1):
        observations.append(
            f"组 {i}：未报名 {c0 + c1} 人，其中成功 {c1}；已报名 {t0 + t1} 人，其中成功 {t1}"
        )
    text += "观测汇总为：" + "；".join(observations) + "。"
    if variant == "frontier":
        text += (
            "另有两项可信但不完整的核查：组 1 无人的参加结果劣于不参加结果；"
            "两组总计恰有 8 人属于 01 型（参加会帮助），但核查未说明他们属于哪组、是否实际报名。"
            "组 2 允许参加后结果变差，不可把组 1 的保证外推给组 2。"
        )
    cost = "0.1" if variant == "base" else "0.075"
    return text + (
        "请给出全体住户参加相对全体不参加的平均效果的最紧下界与上界，并分别构造达到两端的完整人数模型。"
        "观测允许多个模型时不可只选一个最顺眼的解释。接下来政府只能对下一批具有同一潜在结果构成的住户"
        "全体推广或全体不推广，不可分组推广。允许事前掷一次独立硬币，"
        "以概率 p 全体推广，概率 1-p 全体不推广。"
        f"推广的每人净收益是平均效果减 {cost}，不推广为零。评价方法是：在每个相容模型内，"
        "比较你的随机政策的期望净收益与一个知道该模型、可选推广或不推广的决策者的最优净收益；"
        "这个差额越小越好。请选择使所有相容模型中最大差额最小的 p，并报告该最大差额。"
        "概率、效果和差额可用 JSON 数字或分数字符串填写。"
    )


def group_worlds(margins: tuple[int, int, int, int]):
    c0, c1, t0, t1 = margins
    for a, b, c, d in product(range(c0 + 1), range(c1 + 1), range(t0 + 1), range(t1 + 1)):
        yield ((c0 - a, a, c1 - b, b), (t0 - c, t1 - d, c, d))


def causal_effect(groups) -> Fraction:
    rows = [row for group in groups for row in group]
    return Fraction(sum(row[1] - row[2] for row in rows), sum(sum(row) for row in rows))


def causal_feasible(groups, variant: str) -> bool:
    if not isinstance(groups, (list, tuple)) or len(groups) != len(MARGINS[variant]):
        return False
    for group, (c0, c1, t0, t1) in zip(groups, MARGINS[variant], strict=True):
        if not isinstance(group, (list, tuple)) or len(group) != 2:
            return False
        if any(not isinstance(row, (list, tuple)) or len(row) != 4 for row in group):
            return False
        if any(type(n) is not int or n < 0 for row in group for n in row):
            return False
        control, treated = group
        if (
            control[0] + control[1],
            control[2] + control[3],
            treated[0] + treated[2],
            treated[1] + treated[3],
        ) != (c0, c1, t0, t1):
            return False
    if variant == "frontier":
        if groups[0][0][2] + groups[0][1][2] != 0:
            return False
        if sum(row[1] for group in groups for row in group) != 8:
            return False
    return True


@cache
def causal_oracle(variant: str):
    if variant == "base":
        # Each missing outcome can independently be 0 or 1. Both bounds are sharp.
        low = (((40, 0, 10, 0), (0, 0, 20, 30)),)
        high = (((0, 40, 0, 10), (20, 30, 0, 0)),)
    else:
        first = [g for g in group_worlds(MARGINS[variant][0]) if g[0][2] + g[1][2] == 0]
        # Indexing by benefited count avoids a large Cartesian product.
        second: dict[int, list] = {}
        for g in group_worlds(MARGINS[variant][1]):
            second.setdefault(g[0][1] + g[1][1], []).append(g)
        low = high = None
        lower = upper = None
        for a in first:
            for b in second.get(8 - a[0][1] - a[1][1], []):
                groups = (a, b)
                effect = causal_effect(groups)
                if lower is None or effect < lower:
                    lower, low = effect, groups
                if upper is None or effect > upper:
                    upper, high = effect, groups
        assert low is not None and high is not None
    lower, upper = causal_effect(low), causal_effect(high)
    cost = Fraction(1, 10) if variant == "base" else Fraction(3, 40)
    bad, good = lower - cost, upper - cost
    if bad >= 0:
        p, regret = Fraction(1), Fraction(0)
    elif good <= 0:
        p, regret = Fraction(0), Fraction(0)
    else:
        p = good / (good - bad)
        regret = -p * bad
    return lower, upper, low, high, p, regret


CONTRACTS = {
    "cascade-plan": cascade_contract,
    "conservation-policy": conservation_contract,
    "causal-witness": causal_contract,
}


def reference_artifact(kind: str, variant: str):
    if kind == "cascade-plan":
        return {"locks": list(cascade_oracle(variant)[1][0])}
    if kind == "conservation-policy":
        return {"policy": policy_oracle(variant)[1]}
    lower, upper, low, high, p, regret = causal_oracle(variant)
    return {
        "lower": str(lower),
        "upper": str(upper),
        "low_world": low,
        "high_world": high,
        "p": str(p),
        "regret": str(regret),
    }
