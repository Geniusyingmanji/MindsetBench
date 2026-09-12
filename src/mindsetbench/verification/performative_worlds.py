"""Finite inverse models and dual-purpose experiments, with no model code execution."""

from collections import defaultdict
from copy import deepcopy
from functools import cache
from itertools import combinations, product

SEATS = ("撰稿", "译制", "剧场", "志愿")
INITIAL = (1, 0, 1, 0)
WEIGHTS = (5, 3, 4, 6)
# Every historical session is independent and unclamped; only a pair's count is read.
RECORDS = (
    ((1, 0, 0, 0), (0, 2), 0),
    ((0, 1, 0, 1), (1, 3), 1),
    ((1, 1, 1, 0), (0, 1), 1),
    ((0, 0, 1, 1), (2, 3), 2),
)
PAIRINGS = tuple(combinations(range(4), 2))
QUERIES = tuple(product(range(4), (0, 1), PAIRINGS))
ACTIONS = tuple(a for n in range(3) for a in combinations(range(4), n))
CRITERIA = (
    "compatible-model-count",
    "compatible-countermodels",
    "different-counterfactuals",
    "executable-all-branches",
    "optimal-worst-cost",
    "truthful-cost-certificate",
)


def step(world, state, clamp=()):
    result = [state[parent] ^ flip for parent, flip in world]
    for seat, value in clamp:
        result[seat] = value
    return tuple(result)


@cache
def worlds():
    candidates = product(
        *[tuple((j, b) for j in range(4) if j != i for b in (0, 1)) for i in range(4)]
    )
    return tuple(
        w
        for w in candidates
        if all(sum(step(w, start)[i] for i in pair) == count for start, pair, count in RECORDS)
    )


@cache
def terminal(index, state, action):
    world = worlds()[index]
    clamped = tuple((i, 1) for i in action)
    end = step(world, step(world, step(world, state, clamped), clamped))
    loss = 2 * len(action) + sum(w for w, bit in zip(WEIGHTS, end, strict=True) if not bit)
    return loss, end


def root_belief():
    return tuple((i, INITIAL) for i in range(len(worlds())))


@cache
def branches(belief, query, variant):
    forced, bit, pair = query
    groups = defaultdict(list)
    for i, state in belief:
        end = step(worlds()[i], state, ((forced, bit),))
        observation = sum(end[j] for j in pair)
        groups[observation].append((i, INITIAL if variant == "base" else end))
    return tuple((k, tuple(v)) for k, v in sorted(groups.items()))


@cache
def solve(belief, remaining, variant):
    value, action = min((max(terminal(i, s, a)[0] for i, s in belief), a) for a in ACTIONS)
    best = {"fund": [SEATS[i] for i in action]}
    if remaining:
        for query in QUERIES:
            children = branches(belief, query, variant)
            # Every further experiment costs one. Early pruning never assumes
            # informative queries are the only useful ones: they can steer state.
            solutions = [(k, solve(b, remaining - 1, variant)) for k, b in children]
            candidate = 1 + max(v for _, (v, _) in solutions)
            if candidate < value:
                value = candidate
                seat, bit, pair = query
                best = {
                    "force": [SEATS[seat], bit],
                    "read": [SEATS[i] for i in pair],
                    "then": {str(k): tree for k, (_, tree) in solutions},
                }
    return value, best


def oracle(variant):
    if variant not in {"base", "frontier"}:
        raise ValueError("unknown performative variant")
    value, tree = solve(root_belief(), 2, variant)
    return value, deepcopy(tree)


def parse_world(value):
    if not isinstance(value, dict) or set(value) != set(SEATS):
        raise ValueError("model must describe every seat")
    world = []
    for i, name in enumerate(SEATS):
        rule = value[name]
        if not isinstance(rule, dict) or set(rule) != {"watch", "mode"}:
            raise ValueError("each rule requires watch and mode")
        if not isinstance(rule["watch"], str) or rule["watch"] not in SEATS:
            raise ValueError("unknown watched seat")
        parent = SEATS.index(rule["watch"])
        if parent == i or rule["mode"] not in ("follow", "avoid"):
            raise ValueError("self reference or unknown mode")
        world.append((parent, int(rule["mode"] == "avoid")))
    return tuple(world)


def encode_world(world):
    return {
        name: {"watch": SEATS[parent], "mode": "avoid" if bit else "follow"}
        for name, (parent, bit) in zip(SEATS, world, strict=True)
    }


def seat_list(value, *, size=None):
    if (
        not isinstance(value, list)
        or any(type(n) is not str or n not in SEATS for n in value)
        or len(value) != len(set(value))
        or (size is not None and len(value) != size)
    ):
        raise ValueError("unknown, duplicated or wrong number of seats")
    return tuple(sorted(SEATS.index(n) for n in value))


def execute(tree, belief, remaining, variant):
    if not isinstance(tree, dict):
        raise ValueError("policy node must be an object")
    if set(tree) == {"fund"}:
        action = seat_list(tree["fund"])
        if len(action) > 2:
            raise ValueError("at most two final subsidies")
        return {i: terminal(i, s, action)[0] for i, s in belief}
    if set(tree) != {"force", "read", "then"} or remaining == 0:
        raise ValueError("invalid node or experiment budget exceeded")
    force = tree["force"]
    if (
        not isinstance(force, list)
        or len(force) != 2
        or type(force[0]) is not str
        or force[0] not in SEATS
        or type(force[1]) is not int
        or force[1] not in (0, 1)
    ):
        raise ValueError("force must be [seat, integer 0 or 1]")
    pair = seat_list(tree["read"], size=2)
    query = (SEATS.index(force[0]), force[1], pair)
    groups = branches(belief, query, variant)
    if not isinstance(tree["then"], dict) or set(tree["then"]) != {str(k) for k, _ in groups}:
        raise ValueError("then must cover exactly the reachable counts")
    costs = {}
    for k, b in groups:
        costs.update(
            {i: 1 + c for i, c in execute(tree["then"][str(k)], b, remaining - 1, variant).items()}
        )
    return costs


def reference(variant):
    first = 0
    second = next(
        i
        for i in range(len(worlds()))
        if terminal(i, INITIAL, (2,))[1] != terminal(first, INITIAL, (2,))[1]
    )
    value, tree = oracle(variant)
    return {
        "model_count": len(worlds()),
        "countermodels": [encode_world(worlds()[i]) for i in (first, second)],
        "policy": tree,
        "worst_cost": value,
    }


def assess(value, variant):
    passed = dict.fromkeys(CRITERIA, False)
    metrics = {"feasible": 0.0}
    if set(value) != {"model_count", "countermodels", "policy", "worst_cost"}:
        raise ValueError("expected model_count, countermodels, policy and worst_cost")
    if type(value["model_count"]) is not int or type(value["worst_cost"]) is not int:
        raise ValueError("counts and cost must be integers")
    passed["compatible-model-count"] = value["model_count"] == len(worlds())
    pair = value["countermodels"]
    if not isinstance(pair, list) or len(pair) != 2:
        raise ValueError("two countermodels required")
    parsed = [parse_world(w) for w in pair]
    passed["compatible-countermodels"] = all(w in worlds() for w in parsed)
    if passed["compatible-countermodels"]:
        outcomes = [terminal(worlds().index(w), INITIAL, (2,))[1] for w in parsed]
        passed["different-counterfactuals"] = outcomes[0] != outcomes[1]
    try:
        costs = execute(value["policy"], root_belief(), 2, variant)
    except (ValueError, TypeError, KeyError, RecursionError):
        return passed, metrics
    actual, best = max(costs.values()), oracle(variant)[0]
    passed["executable-all-branches"] = True
    passed["optimal-worst-cost"] = actual == best
    passed["truthful-cost-certificate"] = value["worst_cost"] == actual
    metrics.update(
        feasible=1.0,
        worst_cost=actual,
        oracle_cost=best,
        excess_cost=actual - best,
        compatible_witnesses=float(passed["compatible-countermodels"]),
        distinguishes_proposal=float(passed["different-counterfactuals"]),
    )
    return passed, metrics


def contract(variant):
    return (
        "这是虚构文学节的机制研究沙盘，不是对真实群体心理的断言。四席代号为撰稿、译制、剧场、志愿；"
        "每席每期只有参与(1)与缺席(0)。访谈确认：每席固定只参考另外一席，不参考自己，"
        "不同席可以参考同一席；它要么一直跟随（参考席上一期参与则自己新一期参与，反之缺席），"
        "要么一直避同（参考席上一期参与则自己新一期缺席，反之参与）。参考对象与类型未知且始终固定，"
        "除这些规则没有别的机制、噪声或外部冲击。每次全部席同步更新，不在一期内连锁更新。\n"
        "四场独立旧演练没有干预，各只有一次更新。期初参与席与期末局部计数记录如下：\n"
        "甲：期初仅撰稿参与；期末撰稿与剧场合计零席参与。\n"
        "乙：期初译制、志愿参与；期末译制与志愿合计一席参与。\n"
        "丙：期初撰稿、译制、剧场参与；期末撰稿与译制合计一席参与。\n"
        "丁：期初剧场、志愿参与；期末剧场与志愿合计两席参与。\n"
        "每条没列出的期初席均缺席，期末没被计数的席没有观测；每次使用同一套未知规则。"
        "统计全部满足旧记录的完整规则组有多少种，不给它们假定概率。再给两组相容规则，"
        "它们对于从撰稿、剧场参与的状态开始、不做试探、仅给剧场正式补贴这一提案，预测的最终四席参与状态不同。"
        "这是不可识别见证，不是要求猜真实规则。正式补贴的时间定义见下。\n"
        "现在也从仅撰稿、剧场参与开始。可事先提交一棵确定性策略，最多做两次试探，然后开始正式补贴。"
        "每次试探付一分：自己任选一席约定它新一期为参与或缺席，并任选两个不同席读取新一期合计参与数。"
        "试探产生一次同步更新；指定席的新值被约定值覆盖，其余席按各自规则看本次更新前的状态，"
        "不是看到被覆盖的新值立即跟随。计数在覆盖完成后读取，准确返回0、1或2，但不告知谁参与。"
        "被约定席也允许属于计数对，允许重复试探。"
        + (
            "本题每次试探在可重置的独立复刻演练中进行：每次都从仅撰稿、剧场参与开始，"
            "读取计数后完全复位；正式补贴也从这个初态开始，只有获得的规则信息保留。"
            if variant == "base"
            else "本题不能复位：每次试探后的真实四席状态直接成为下一次试探或正式补贴的初态，"
            "即使其中一些状态没有被看到也会保留。更新规则本身不变；保留的是参与状态，不是强制约定。"
        )
        + "\n每个停止节点任选至多两席给予正式补贴（也可以零席）。每个受补贴席总共花两分，"
        "使它在接下来连续两次同步更新的新状态都为参与；其他席仍看各次更新前的状态按规则变化。"
        "随后所有补贴撤去，再做一次无强制的同步更新，此时才核算最终缺席损失："
        "撰稿缺席五分、译制三分、剧场四分、志愿六分。总成本=本路径试探次数+补贴席数乘二+最终缺席损失。"
        "目标是在全部相容固定规则组中，使这棵策略的最坏总成本尽可能小；不要求在所有世界选同一终局动作，"
        "不要求把规则唯一识别。提交最优策略和真实最坏成本。只按可达回复分支执行，任何一个相容世界都不能漏掉。"
    )
