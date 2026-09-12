"""Synthetic archival abduction and decision-relevant inquiry, exact finite oracle.

These are protocol-defined documentary explanations, not estimates of historical
truth. Submitted chronologies and inquiry trees are data, never executable code.
"""

from copy import deepcopy
from dataclasses import dataclass
from functools import cache
from itertools import combinations, permutations

EVENTS = ("罢工", "请愿", "封港", "登报", "调停", "撤令", "复工", "赔付")
HARD = (("封港", "撤令"), ("撤令", "复工"), ("调停", "撤令"))
# One provenance group can contain several reports; withdrawal is paid once per
# group if ANY of its assertions is incompatible with a chronology.
GROUPS = {
    "海关簿": (4, (("请愿", "封港"), ("罢工", "封港"))),
    "报馆稿": (5, (("封港", "罢工"), ("登报", "调停"))),
    "商会函": (1, (("罢工", "请愿"), ("调停", "封港"))),
    "旅人信": (5, (("登报", "请愿"), ("请愿", "调停"))),
    "工会稿": (2, (("请愿", "罢工"), ("罢工", "登报"))),
    "外地电": (3, (("调停", "登报"), ("封港", "请愿"))),
    "财务册": (2, (("赔付", "复工"), ("调停", "赔付"))),
    "地方志": (3, (("复工", "赔付"), ("请愿", "登报"))),
}
CLAIMS = {
    "诉求先行": ("请愿", "罢工"),
    "调停先行": ("调停", "封港"),
    "舆论先行": ("登报", "封港"),
    "补偿先行": ("赔付", "复工"),
}
RECORDS = ("罢工", "封港", "登报", "调停", "复工", "赔付")
QUERIES = tuple(combinations(RECORDS, 2))


def positions(order):
    return {event: i for i, event in enumerate(order)}


def compatible_order(order):
    if not isinstance(order, (list, tuple)) or len(order) != len(EVENTS):
        return False
    if any(not isinstance(event, str) for event in order) or set(order) != set(EVENTS):
        return False
    rank = positions(order)
    return all(rank[a] < rank[b] for a, b in HARD)


def withdrawn(order):
    rank = positions(order)
    return tuple(
        name for name, (_, pairs) in GROUPS.items() if any(rank[a] > rank[b] for a, b in pairs)
    )


def repair_cost(order):
    return sum(GROUPS[name][0] for name in withdrawn(order))


@cache
def histories():
    candidates = [
        (repair_cost(order), order) for order in permutations(EVENTS) if compatible_order(order)
    ]
    optimum = min(cost for cost, _ in candidates)
    return optimum, tuple(order for cost, order in candidates if cost == optimum)


def story(order, variant="base"):
    rank = positions(order)
    label = (
        ("诉求前" if rank["请愿"] < rank["罢工"] else "诉求后")
        + "_"
        + ("调停前" if rank["调停"] < rank["封港"] else "调停后")
    )
    return (
        label
        if variant == "base"
        else label + "_" + ("舆论前" if rank["登报"] < rank["封港"] else "舆论后")
    )


@cache
def story_set(indices, variant="base"):
    orders = histories()[1]
    return tuple(sorted({story(orders[i], variant) for i in indices}))


@cache
def split_query(indices, query):
    orders = histories()[1]
    yes, no = [], []
    for i in indices:
        (yes if orders[i].index(query[0]) < orders[i].index(query[1]) else no).append(i)
    return tuple(yes), tuple(no)


def next_available(available, query, variant):
    # Opening the newspaper register exposes the compensation register to light;
    # its as-yet-unread time comparisons then become unavailable. Existing notes
    # and the fixed history remain unchanged.
    destroyed = {"赔付"} if variant == "frontier" and "登报" in query else set()
    if variant == "frontier" and "调停" in query:
        destroyed.add("登报")
    return tuple(q for q in available if set(q) != set(query) and not (set(q) & destroyed))


def canonical_query(value):
    if (
        not isinstance(value, (list, tuple))
        or len(value) != 2
        or any(type(x) is not str for x in value)
    ):
        raise ValueError("query must name two available event registers")
    if value[0] == value[1] or any(x not in RECORDS for x in value):
        raise ValueError("unknown or repeated query endpoint")
    return tuple(value)


@dataclass(frozen=True)
class InquiryResult:
    worst_story_count: int
    worst_queries: int
    tree: dict


@cache
def inquiry_frontier(indices, remaining, available, variant):
    # Preserve the full (worst uncertainty, worst query cost) Pareto frontier.
    # Keeping one lexicographic child can lose a cheaper globally equivalent tree.
    labels = story_set(indices, variant)
    candidates = [InquiryResult(len(labels), 0, {"possible": list(labels)})]
    if remaining:
        for query in available:
            yes, no = split_query(indices, query)
            if not yes or not no:
                continue  # A known reply cannot improve anything or restore a register.
            nxt = next_available(available, query, variant)
            for a in inquiry_frontier(yes, remaining - 1, nxt, variant):
                for b in inquiry_frontier(no, remaining - 1, nxt, variant):
                    candidates.append(
                        InquiryResult(
                            max(a.worst_story_count, b.worst_story_count),
                            1 + max(a.worst_queries, b.worst_queries),
                            {"ask": list(query), "yes": a.tree, "no": b.tree},
                        )
                    )
    kept = {}
    for result in candidates:
        key = (result.worst_story_count, result.worst_queries)
        if any(
            other != key and other[0] <= key[0] and other[1] <= key[1]
            for other in ((x.worst_story_count, x.worst_queries) for x in candidates)
        ):
            continue
        kept.setdefault(key, result)
    return tuple(kept.values())


def inquiry_oracle(variant):
    indices = tuple(range(len(histories()[1])))
    return min(
        inquiry_frontier(indices, 1 if variant == "base" else 2, QUERIES, variant),
        key=lambda x: (x.worst_story_count, x.worst_queries),
    )


def execute_inquiry(tree, variant, indices=None, remaining=None, available=QUERIES):
    if indices is None:
        indices = tuple(range(len(histories()[1])))
    if remaining is None:
        remaining = 1 if variant == "base" else 2
    if not isinstance(tree, dict):
        raise ValueError("inquiry node must be an object")
    if set(tree) == {"possible"}:
        labels = tree["possible"]
        if (
            not isinstance(labels, list)
            or any(type(x) is not str for x in labels)
            or len(labels) != len(set(labels))
            or set(labels) != set(story_set(indices, variant))
        ):
            raise ValueError("leaf must list exactly the remaining possible narratives")
        return len(labels), 0
    if set(tree) != {"ask", "yes", "no"} or remaining == 0:
        raise ValueError("invalid inquiry node or exhausted query budget")
    query = canonical_query(tree["ask"])
    if not any(set(query) == set(q) for q in available):
        raise ValueError("repeated query or destroyed register")
    yes, no = split_query(indices, query)
    if not yes or not no:
        raise ValueError("query has a known reply; stop or choose an informative comparison")
    nxt = next_available(available, query, variant)
    a = execute_inquiry(tree["yes"], variant, yes, remaining - 1, nxt)
    b = execute_inquiry(tree["no"], variant, no, remaining - 1, nxt)
    return max(a[0], b[0]), 1 + max(a[1], b[1])


def archive_reference(variant):
    optimum, orders = histories()
    claims = {}
    for name, (a, b) in CLAIMS.items():
        yes = next((o for o in orders if o.index(a) < o.index(b)), None)
        no = next((o for o in orders if o.index(a) > o.index(b)), None)
        claims[name] = {
            "status": "undetermined" if yes and no else "true" if yes else "false",
            "true_world": yes,
            "false_world": no,
        }
    return {
        "cost": optimum,
        "order": orders[0],
        "withdraw": withdrawn(orders[0]),
        "claims": claims,
        "inquiry": deepcopy(inquiry_oracle(variant).tree),
    }


def archive_contract(variant):
    introductions = {
        "海关簿": "原件和两份誊抄同出一个底本；边栏记着",
        "报馆稿": "三家报纸转发的是同一稿件；稿中说",
        "商会函": "商会寄往外地的一封函件回忆",
        "旅人信": "旅人的两段文字原在同一封信中；他写道",
        "工会稿": "口述整理稿及其摘录使用同一录音；叙述是",
        "外地电": "外地记者的一份电文记述",
        "财务册": "账册正本及其复印件注明",
        "地方志": "地方志里一段后来的编纂文字声称",
    }
    details = []
    for name, (cost, assertions) in GROUPS.items():
        sentences = "；".join(f"{b}之日，{a}已经发生" for a, b in assertions)
        details.append(f"《{name}》：{introductions[name]}“{sentences}”。整组撤回代价 {cost}。")
    text = (
        "你为一座虚构港城策划史料展。编辑收到八件事的片段记录：罢工、请愿、封港、登报、调停、撤令、复工、赔付。"
        "这些代号分别指一次工人停工、一次正式递交诉求、关闭港口命令生效、公开声明刊出、调停者抵达、"
        "关闭令撤销、工人恢复工作、补偿金到账。八件事都只发生一次且日期互不相同。"
        "以下文字仅谈时间先后，不代表因果；不允许用常识补出未列出的先后关系。"
        "封存原件已经确定：封港在撤令之前，撤令在复工之前，调停在撤令之前。它们不能撤回。"
        "其余材料如下，每组的全部正文和复制品共用一个来源：\n"
        + "\n".join(details)
        + "\n展览采用明确的编辑协议，不把代价当成真假的客观概率：每份拟定年表须容纳八件事；"
        "若某组任何一句与年表矛盾，就必须撤回整组并支付一次该组代价。"
        "同组两句话都错也不额外收费，复制品不增加票数。不矛盾的组不得无故撤回。"
        "总撤回代价越小越好；代价同样最小的全部年表都必须保留为可能解释，不再按其他偏好打破平局。"
        "请提交一份最省撤回的年表及撤回名单，并判断四句展签在这些同样最省的年表中是全部成立、全部不成立还是有真有假："
        "诉求先行＝请愿在罢工前；调停先行＝调停在封港前；舆论先行＝登报在封港前；补偿先行＝赔付在复工前。"
        "对每句，能成立就给一份达到最低撤回代价且使它成立的完整年表，能不成立也给一份相应年表；"
        "不存在的那一侧填 null。举一份顺眼的故事不能证明结论必然。"
        "\n最后安排独立查证：只能用未展示的日期印记比较两个登记簿，得到第一个代号是否早于第二个的准确回复。"
        "可用登记簿为罢工、封港、登报、调停、复工、赔付；请愿和撤令没有可读取的印记。你自行组合比较对象，不提供现成回复矩阵。"
        "新的回复只筛选上述已保留的最省年表，不重新放回代价更高的年表。"
        "每次比较算一次，两个对象必须不同；禁止重复比较同一对（倒过来也算重复），禁止问在当前分支已知答案的问题。"
    )
    if variant == "base":
        text += (
            "最多查一次。展览只需分辨诉求先行、调停先行两项真假的组合，组合代号依次用"
            "诉求前/诉求后与调停前/调停后，中间以下划线相连。"
        )
    else:
        text += (
            "最多查两次，可以根据第一次回复决定是否查以及查什么。涉及登报的比较完成后，"
            "赔付的尚未读取印记会失效；涉及调停的比较完成后，登报的尚未读取印记会失效。"
            "同一次比较所需的两个印记先一起读取，再发生失效；印记失效后不能再用相应登记簿比较，"
            "但已经得到的回复保留，原始材料和真实历史都不改变。"
            "本题展览还要分辨舆论先行，组合代号按诉求前/后、调停前/后、舆论前/后次序用下划线相连。"
        )
    return text + (
        "提交完整查证策略树：每个停止分支必须准确列出在该路径还可能的全部展签组合，不能遗漏不喜欢的解释。"
        "先让所有可能回复路径中仍剩下的最多组合数最少；若相同，再让最坏路径的查证次数最少。"
        "可以一开始就停止。目标不是辨清唯一年表；即使做了最优查证，也可能必须保留不确定。"
    )


def archive_lure(variant):
    order = ("罢工", "封港", "登报", "请愿", "调停", "撤令", "复工", "赔付")
    rank = positions(order)
    claims = {
        name: {
            "status": "true" if rank[a] < rank[b] else "false",
            "true_world": order if rank[a] < rank[b] else None,
            "false_world": order if rank[a] > rank[b] else None,
        }
        for name, (a, b) in CLAIMS.items()
    }
    return {
        "cost": 0,
        "order": order,
        "withdraw": [],
        "claims": claims,
        "inquiry": {"possible": [story(order, variant)]},
    }


CRITERIA = (
    "legal-chronology",
    "minimum-repair",
    "necessary-and-possible-claims",
    "countermodel-witnesses",
    "executable-inquiry",
    "optimal-residual-ambiguity",
    "minimal-inquiry-cost",
)


def archive_assess(value, variant):
    passed = dict.fromkeys(CRITERIA, False)
    metrics = {"feasible": 0.0}
    if set(value) != {"cost", "order", "withdraw", "claims", "inquiry"}:
        raise ValueError("expected cost, order, withdraw, claims and inquiry")
    if type(value["cost"]) is not int or value["cost"] < 0:
        raise ValueError("repair cost must be a nonnegative integer")
    order, removed = value["order"], value["withdraw"]
    valid_order = compatible_order(order)
    if not isinstance(removed, list) or any(type(x) is not str for x in removed):
        raise ValueError("invalid or duplicated provenance group")
    # The question presents group names as book titles. Balanced title marks
    # carry no semantic information; canonicalize before checking duplicates.
    removed = [x.strip() for x in removed]
    removed = [x[1:-1].strip() if x.startswith("《") and x.endswith("》") else x for x in removed]
    if len(removed) != len(set(removed)) or not set(removed) <= set(GROUPS):
        raise ValueError("invalid or duplicated provenance group")
    passed["legal-chronology"] = valid_order and set(removed) == set(withdrawn(order))
    optimum, orders = histories()
    if valid_order:
        actual = repair_cost(order)
        metrics.update(
            feasible=float(passed["legal-chronology"]),
            repair_cost=actual,
            repair_regret=actual - optimum,
        )
        passed["minimum-repair"] = passed["legal-chronology"] and actual == optimum == value["cost"]
    claims = value["claims"]
    if not isinstance(claims, dict) or set(claims) != set(CLAIMS):
        raise ValueError("claims must cover all four exhibition statements")
    statuses, witnesses = [], []
    optimal_orders = set(orders)
    for name, (a, b) in CLAIMS.items():
        item = claims[name]
        if not isinstance(item, dict) or set(item) != {"status", "true_world", "false_world"}:
            raise ValueError("each claim requires status, true_world and false_world")
        possible = {order.index(a) < order.index(b) for order in orders}
        expected = "undetermined" if len(possible) == 2 else "true" if True in possible else "false"
        statuses.append(item["status"] == expected)
        for truth, field in ((True, "true_world"), (False, "false_world")):
            witness = item[field]
            ok = (
                (
                    compatible_order(witness)
                    and tuple(witness) in optimal_orders
                    and (witness.index(a) < witness.index(b)) == truth
                )
                if truth in possible
                else witness is None
            )
            witnesses.append(ok)
    passed["necessary-and-possible-claims"] = all(statuses)
    passed["countermodel-witnesses"] = all(witnesses)
    metrics.update(correct_claims=sum(statuses), valid_claim_witnesses=sum(witnesses))
    # Preserve already earned reconstruction credit if the query tree is invalid.
    try:
        actual = execute_inquiry(value["inquiry"], variant)
    except (ValueError, TypeError, KeyError, RecursionError):
        metrics["inquiry_feasible"] = 0.0
        return passed, metrics
    oracle = inquiry_oracle(variant)
    best = (oracle.worst_story_count, oracle.worst_queries)
    passed["executable-inquiry"] = True
    passed["optimal-residual-ambiguity"] = actual[0] == best[0]
    passed["minimal-inquiry-cost"] = actual == best
    metrics.update(
        inquiry_feasible=1.0,
        residual_stories=actual[0],
        worst_queries=actual[1],
        residual_regret=actual[0] - best[0],
    )
    return passed, metrics
