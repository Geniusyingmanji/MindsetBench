"""Paired interventions: a solver, a second calculation and a worked witness per side."""

# ruff: noqa: E501
from collections import Counter
from fractions import Fraction as F
from itertools import combinations, pairwise, product


def out(*xs):
    return ";".join(map(str, xs))


def card(problem, answer, other, reason):
    if answer != other:
        raise ValueError((problem, answer, other))
    return dict(problem=problem, answer=answer, solution=reason)


def packing(r):
    n = r.randint(17, 26)
    k = r.randint(4, 6)
    d = r.choice([2, 3])
    bad = sorted(r.sample(range(n), 3))
    if n < k * d + 1:
        return

    def side(loop):
        # Count using a transfer recursion, then audit against direct enumeration.
        from functools import lru_cache

        @lru_cache(None)
        def dp(start, left, first):
            if not left:
                return 1
            return sum(
                dp(x + d, left - 1, x if first < 0 else first)
                for x in range(start, n)
                if x not in bad and (not loop or first < 0 or n - x + first >= d)
            )

        def valid(p):
            return all(
                (min(y - x, n - y + x) if loop else y - x) >= d for x, y in combinations(p, 2)
            )

        sols = [p for p in combinations([x for x in range(n) if x not in bad], k) if valid(p)]
        if not sols:
            return
        a = min(x for x in range(n) if x not in bad)
        q = (
            f"编号0至{n - 1}，其中{bad}禁止选用。必须恰选{k}处。"
            + ("首尾连接，取双向较短距离。" if loop else "首尾不连接，距离为编号差的绝对值。")
            + f"任两处距离至少{d}。求合法集合数、其中含最小可选编号的集合数。"
        )
        return card(
            q,
            out(dp(0, k, -1), dp(a + d, k - 1, a)),
            out(len(sols), sum(a in p for p in sols)),
            f"从小到大选取，每次跳过接下来{d - 1}处，跳过禁用点。固定首项{a}再数一次。"
            + ("保留首项检查回绕。" if loop else "无需检查回绕。"),
        )

    return side(False), side(True)


def incentives(r):
    # Contracts form a menu; the outside option is not another payment.
    gains = r.sample(range(19, 65), 5)
    harm = r.sample(range(7, 45), 5)
    bonus = r.sample(range(1, 21), 5)
    base = r.randint(5, 15)

    def side(bound):
        options = []
        witness = []
        for i, (a, b, c) in enumerate(zip(gains, harm, bonus, strict=True)):
            for payment in range(66):
                if a - payment >= base and (not bound or payment >= b):
                    options.append((-(a - payment + payment - b + c), payment, i))
            if a - base >= (b if bound else 0):
                witness.append((a - b + c, -(b if bound else 0), -i))
        if not options:
            return
        neg, p, i = min(options)
        z, q, j = max(witness)
        text = (
            f"必须选一个项目。A至E的运营增收{gains}、居民损失{harm}、其他人受益{bonus}。运营方可给居民非负整数补偿，自己补后增收至少{base}。"
            + ("居民补后不得净受损。" if bound else "居民没有否决权，允许净受损。")
            + "最大化三方净增之和，同分依次取补偿低、字母早者。答项目字母、补偿、三方合计净增。"
        )
        return card(
            text,
            out("ABCDE"[i], p, -neg),
            out("ABCDE"[-j], -q, z),
            f"转账在合计中抵消。可行项目及净额{[('ABCDE'[-x], v) for v, _, x in witness]}，只支付满足约束的最小补偿。",
        )

    return side(False), side(True)


def diffusion(r):
    edges = r.sample(list(combinations("ABCDEFG", 2)), r.randint(10, 14))
    thresholds = {x: r.choice([1, 2, 2, 3]) for x in "ABCDEFG"}
    neighbors = {x: {v for edge in edges if x in edge for v in edge if v != x} for x in thresholds}
    if min(map(len, neighbors.values())) < 1:
        return

    def side(strict):
        results = []
        closures = []
        for first in combinations(thresholds, 2):
            active = set(first)
            rounds = 0
            while True:
                new = {
                    x for x in thresholds if len(neighbors[x] & active) >= thresholds[x] + strict
                } - active
                if not new:
                    break
                active |= new
                rounds += 1
            results.append((-len(active), "".join(first), rounds))
            times = dict.fromkeys(first, 0)
            for _ in range(7):
                for x, t in thresholds.items():
                    arrivals = sorted(times.get(y, 100) for y in neighbors[x])
                    if len(arrivals) >= t + strict and arrivals[t + strict - 1] < 99:
                        times[x] = min(times.get(x, 100), 1 + arrivals[t + strict - 1])
            closures.append((-len(times), "".join(first), max(times.values())))
        neg, s, h = min(results)
        n2, s2, h2 = min(closures)
        q = (
            f"七个参与者A至G，双向关系仅有{' '.join(a + b for a, b in edges)}。各自门槛依次{list(thresholds.values())}。起初任选两人加入；以后每轮开头，尚未加入者在已加入邻居数"
            + ("严格超过" if strict else "达到或超过")
            + "自身门槛时同步加入，永不退出。使最终人数最多，平手取字母升序串最早的一对。答起始二人串、最终人数、后续有新增的轮数。"
        )
        return card(
            q,
            out(s, -neg, h),
            out(s2, -n2, h2),
            f"对21种种子对求闭包。最优{s}，最终{-neg}人，共有{sum(x == neg for x, _, _ in results)}对达到该人数。种子本身不计轮数。",
        )

    return side(False), side(True)


def evidence(r):
    a, c, d, f = r.sample(range(1, 10), 4)
    prior = r.randint(2, 9)

    def side(copy):
        # Two repeats from the same channel can share a latent original.
        def lik(x, z):
            return F(x, 10) * ((1 + F(x, 10)) / 2 if copy else F(x, 10)) * F(10 - z, 10)

        pos = lik(a, c)
        neg = lik(d, f)

        def total(x, z):
            # Equally weighted paths: copy vs new reading; third result is negative.
            return sum(x * (10 - z) * (10 if repeated else x) for repeated in [copy, False])

        u, v = total(a, c), total(d, f)
        q = (
            f"命题成立与不成立的先验赔率1:{prior}。独立读取甲时两种状态下报是的概率分别为{a}/10和{d}/10，独立读取乙时为{c}/10和{f}/10。给定真假后所有新读取相互独立。第二次甲报告"
            + (
                "以一半概率无误复制第一次，否则新读，是否复制与其他因素独立。"
                if copy
                else "一定重新读取。"
            )
            + "现见甲两次均是，乙一次否。求联合似然比（成立除以不成立）、成立的后验概率。"
        )
        return card(
            q,
            out(pos / neg, pos / (pos + prior * neg)),
            out(F(u, v), F(u, u + prior * v)),
            f"两个假设下三份记录的联合概率分别为{pos}和{neg}。先边缘化复制分支再更新赔率。",
        )

    return side(False), side(True)


def timing(r):
    tasks = "ABCDEF"
    times = r.sample(range(2, 15), 6)
    edges = r.sample(list(combinations(range(6), 2)), 7)
    if not any(y == 5 for x, y in edges):
        return
    drop = r.choice(edges)

    def side(delete):
        links = [(x, y) for x, y in edges if not (delete and (x, y) == drop)]

        def duration(fast):
            done = []
            for i, t in enumerate(times):
                done.append(max([done[a] for a, b in links if b == i] or [0]) + t - (i == fast) * 2)
            return max(done)

        def check(j):
            return max(
                sum(times[i] - 2 * (i == j) for i in path)
                for n in range(1, 7)
                for path in combinations(range(6), n)
                if all(e in links for e in pairwise(path))
            )

        opts = [duration(j) for j in range(6)]
        b = min(opts)
        alt = [check(j) for j in range(6)]
        text = f"六项工作A至F各耗时{times}。XY表示X结束才可启动Y。依赖仅有{' '.join(sorted(tasks[x] + tasks[y] for x, y in links))}。人手无限，可并行，从0起尽早开工。限将一项缩短2，允许零工时。答原工期、最佳缩短项字母（平局按字母最早）、新工期。"
        return card(
            text,
            out(duration(-1), tasks[opts.index(b)], b),
            out(check(-1), tasks[alt.index(min(alt))], min(alt)),
            f"逐节点取所有前驱的最晚完成时刻，分别缩短A至F后的工期是{opts}。",
        )

    return side(False), side(True)


def identity(r):
    groups = ["".join(sorted(r.sample("ABCDEF", r.randint(2, 4)))) for _ in range(6)]

    def side(unique):
        def valid(p):
            return (
                (len(set(p)) == 6 if unique else True)
                and all(a != b for a, b in pairwise(p))
                and p[0] != p[-1]
            )

        arr = ["".join(p) for p in product(*groups) if valid(p)]
        if len(arr) < 2:
            return

        def visit(s):
            if len(s) == 6:
                return [s] if s[0] != s[-1] else []
            return [
                z
                for x in groups[len(s)]
                if (not unique or x not in s) and not s.endswith(x)
                for z in visit(s + x)
            ]

        check = visit("")
        assert arr == check
        q = (
            f"六处待定身份在环上按编号1至6排列，允许的代号分别为{groups}。相邻位置不能同名，6与1也相邻。"
            + ("另要求所有代号各用一次。" if unique else "非相邻位置可以同名。")
            + "起点和方向固定，求合法串总数、字典序第二个串、首位可出现的不同代号数。"
        )

        def ans(xs):
            return out(len(xs), xs[1], len({x[0] for x in xs}))

        return card(
            q,
            ans(arr),
            ans(check),
            f"逐位扩展，最后核对首尾。按首位统计{dict(Counter(x[0] for x in arr))}；前两个为{arr[:2]}。",
        )

    return side(True), side(False)


def balance(r):
    a, b = r.sample([2, 3, 4, 5], 2)
    x = r.randint(6, 50)
    u, v = r.sample(range(3, 17), 2)
    n = r.randint(2, 4)

    def side(reverse):
        stages = [(a, u), (b, v)][:: (-1 if reverse else 1)]
        y = x
        for div, inc in stages * n:
            y = F(y, div) + inc
        (_, f), (last, g) = stages
        slope = F(1, a * b)
        intercept = F(f, last) + g
        steady = intercept / (1 - slope)

        def run(y):
            for d, h in stages:
                y = F(y, d) + h
            return y

        assert run(steady) == steady
        return card(
            f"初值{x}。每周期连续执行两段更新{stages}。每个(d,h)表示先将当前值除以d，再增加h，保留精确值。求{n}个完整周期后的值、重复无限多个周期时周期末的极限。",
            out(y, steady),
            out(steady + (x - steady) * slope**n, steady),
            f"一个周期等效为旧值乘{slope}再加{intercept}。从极限值出发一轮后不变。",
        )

    return side(False), side(True)


def threshold(r):
    rows = list(
        zip(
            sorted(r.sample(range(1, 22), 5)),
            sorted(r.sample(range(1, 30), 5), reverse=True),
            strict=True,
        )
    )
    extra = r.sample(range(1, 10), 5)
    m = r.randint(2, 4)

    def side(weight):
        vals = [a * weight + b * 2 + c for (a, b), c in zip(rows, extra, strict=True)]
        best = min(vals)
        idx = vals.index(best)
        scores = sorted(
            (sum([weight] * a + [2] * b) + extra[j], j) for j, (a, b) in enumerate(rows)
        )
        text = f"五种判别设置A到E的(漏掉,误收)次数为{rows}，部署固定代价分别{extra}。每漏掉一次损失{weight}，每误收一次损失2。须选择一个设置使总损失最小，平局取字母最早。答设置字母、最小总损失、若禁用首选后增加的损失。"
        return card(
            text,
            out("ABCDE"[idx], best, sorted(vals)[1] - best),
            out("ABCDE"[scores[0][1]], scores[0][0], scores[1][0] - scores[0][0]),
            f"含部署代价的损失向量为{vals}，按损失和字母两级排序。",
        )

    pair = side(1), side(m + 2)
    return pair if pair[0]["answer"][0] != pair[1]["answer"][0] else None


def cache(r):
    trace = "".join(r.choices("ABCDEFG", k=19))
    cap = r.choice([3, 4])
    fees = r.sample(range(1, 11), 7)

    def side(refresh):
        queue = []
        bill = 0
        miss = 0
        for x in trace:
            if x in queue:
                if not refresh:
                    continue
                queue.remove(x)
            else:
                miss += 1
                bill += fees[ord(x) - 65]
            queue = ([*queue, x])[-cap:]
        stamp = {}
        faults = []
        for t, x in enumerate(trace):
            if x not in stamp:
                faults.append(x)
                if len(stamp) == cap:
                    del stamp[min(stamp, key=stamp.get)]
                stamp[x] = t
            if refresh:
                stamp[x] = t
        text = (
            f"初始空，容量{cap}，依次请求{trace}。A到G每次调入费用为{fees}，在场则免费。不在场时若已满，先逐出时间戳最早者，再调入并写当前时刻。命中时"
            + ("更新时间戳。" if refresh else "不改变时间戳。")
            + "求调入次数、总费用、末态按时间戳从早到晚的字母串。"
        )
        return card(
            text,
            out(miss, bill, "".join(queue)),
            out(
                len(faults),
                sum(fees[ord(x) - 65] for x in faults),
                "".join(sorted(stamp, key=stamp.get)),
            ),
            f"未命中的请求依次为{''.join(faults)}，费用按实际调入的次数累计。",
        )

    return side(True), side(False)


def leader(r):
    u = r.sample(range(1, 25), 9)
    v = r.sample(range(1, 25), 9)

    def side(flip):
        table = [(x, y) for x, y in zip(u, v, strict=True)]
        first = int(flip)

        def group(j):
            return j % 3 if flip else j // 3

        reactions = [
            max((j for j in range(9) if group(j) == g), key=lambda j: table[j][1 - first])
            for g in range(3)
        ]
        w = max(reactions, key=lambda j: table[j][first])

        def label(j):
            return "ABC"[j // 3] + "XYZ"[j % 3]

        possible = [
            j
            for j in range(9)
            if all(
                group(j) != group(k) or table[j][1 - first] >= table[k][1 - first] for k in range(9)
            )
        ]
        opt = next(j for j in possible if all(table[j][first] >= table[k][first] for k in possible))
        q = (
            f"甲选ABC之一，乙选XYZ之一。按AX、AY、AZ、BX、BY、BZ、CX、CY、CZ次序，双方的(甲收益,乙收益)为{table}。"
            + ("乙" if flip else "甲")
            + "先选，另一方看见后行动。都只最大化自己收益且了解规则。求最终组合代码（甲在前）、甲收益、乙收益。"
        )
        return card(
            q,
            out(label(w), *table[w]),
            out(label(opt), *table[opt]),
            f"三个首选分支对应的后手选择形成{[label(j) for j in reactions]}，先手再比较自己的收益。",
        )

    return side(False), side(True)


def cover(r):
    sets = ["".join(sorted(r.sample("ABCDEF", r.randint(2, 4)))) for _ in range(8)]
    fees = r.sample(range(1, 17), 8)
    focus = r.choice("ABCDEF")

    def side(redundant):
        req = {c: 1 + int(c == focus and redundant) for c in "ABCDEF"}
        options = []
        for bits in product(range(2), repeat=8):
            ids = [j for j, b in enumerate(bits) if b]
            counts = Counter("".join(sets[j] for j in ids))
            if all(counts[c] >= n for c, n in req.items()):
                options.append((sum(fees[j] for j in ids), "".join(str(j + 1) for j in ids)))
        if not options:
            return

        def visit(j, need):
            if not any(need):
                return [(0, "")]
            if j == 8:
                return []
            rest = tuple(max(0, n - int(c in sets[j])) for c, n in zip("ABCDEF", need, strict=True))
            return visit(j + 1, need) + [
                (cost + fees[j], str(j + 1) + s) for cost, s in visit(j + 1, rest)
            ]

        def ans(opts):
            return out(*min(opts), sum(x == min(opts)[0] for x, _ in opts))

        text = f"八项服务编号1至8，所能覆盖的群体为{sets}，价格为{fees}。每项最多购买一次，A至F都必须覆盖。群体{focus}须至少有{req[focus]}项服务覆盖。求最低总价、字典序最早的最优编号串（升序连写）、最优组合总数。"
        return card(
            text,
            ans(options),
            ans(visit(0, tuple(req.values()))),
            f"按覆盖重数过滤，剩{len(options)}个可行组合；最低费用组合{sorted(s for v, s in options if v == min(options)[0])}。",
        )

    return side(False), side(True)


def counterfact(r):
    paths = sorted({"".join(sorted(r.sample("ABCDEF", r.randint(2, 4)))) for _ in range(6)})
    if len(paths) < 5:
        return
    costs = [r.randint(1, 5) for _ in range(6)]

    def side(limit):
        legal = []
        for n in range(1, 7):
            for removed in combinations("ABCDEF", n):
                if sum(not set(p).intersection(removed) for p in paths) < limit:
                    legal.append((sum(costs[ord(x) - 65] for x in removed), "".join(removed)))
        fee, ids = min(legal)
        states = []
        for bits in product(range(2), repeat=6):
            live = {x for x, b in zip("ABCDEF", bits, strict=True) if b}
            if sum(set(p) <= live for p in paths) < limit:
                states.append(
                    (
                        sum(c for c, b in zip(costs, bits, strict=True) if not b),
                        "".join(sorted(set("ABCDEF") - live)),
                    )
                )
        q = f"输入A到F初始全真。证据链为{paths}，一条链要求所列输入全真；至少{limit}条链成立时结论成立。可把输入永久改为假，每个输入代价分别为{costs}。求使结论不再成立的最低代价、同费时字典序最早的升序干预串、全部最低代价干预的公共输入字母串（升序，无则X）。"
        optimal = [set(s) for c, s in legal if c == fee]
        common = "".join(sorted(set.intersection(*optimal))) or "X"
        necessary = (
            "".join(x for x in "ABCDEF" if all(x in s for c, s in states if c == min(states)[0]))
            or "X"
        )
        return card(
            q,
            out(fee, ids, common),
            out(*min(states), necessary),
            f"共有{len(optimal)}个最低代价干预。关闭共享输入将同时使所有依赖它的链失效。",
        )

    return side(1), side(2)


# One record per generator: source card, change, domain of the eight host problems.
FAMILIES = [
    (
        packing,
        3,
        "端点连接",
        "路灯安装|录播时段|电车停靠|传感器落点|图版留白|库位选择|课程排班|频段分配",
    ),
    (
        incentives,
        7,
        "受损者否决权",
        "夜间交通|场馆运营|算力中心|社区共享|巡展排期|港口排班|商业街管理|公园活动",
    ),
    (
        diffusion,
        9,
        "阈值严格性",
        "课程选修|作者联署|工具迁移|社团报名|平台协作|志愿排班|馆际互助|协议启用",
    ),
    (
        evidence,
        14,
        "是否存在复制分支",
        "档案来源|调查报告|星图观测|设备报警|图书编目|展品登记|赛事判读|交通记录",
    ),
    (
        timing,
        18,
        "移除一条依赖",
        "书籍编校|舞台施工|剧场换景|展馆开放|课程上线|影片制作|仓储改造|比赛准备",
    ),
    (
        identity,
        23,
        "全局排他性",
        "口译轮值|舞台换角|字幕说话人|稿件署名|编码槽位|展厅导览|配色方案|电台排档",
    ),
    (
        balance,
        26,
        "周期内顺序",
        "广告衰减|缓存热度|库存周转|记忆练习|积分回收|滤波权重|补贴模型|平台活跃度",
    ),
    (
        threshold,
        29,
        "漏判价格",
        "工业检验|天气提示|票据审核|档案检索|字幕纠错|图像识别|声音检测|客流预警",
    ),
    (
        cache,
        33,
        "命中是否刷新",
        "备忘板|展品轮换|词库加载|座席保留|货架展示|图像缓存|练习队列|节目轮播",
    ),
    (
        leader,
        38,
        "行动次序",
        "联办活动|频道选择|剧团合作|竞赛选题|课程互认|展位选择|广告排期|行业标准",
    ),
    (
        cover,
        42,
        "冗余条件",
        "语言支持|交通接驳|学习辅助|无障碍服务|课程先修|馆藏借调|通信覆盖|巡演站点",
    ),
    (
        counterfact,
        48,
        "保留链数",
        "表决规则|项目立项|资格审查|档案采信|推理系统|论证分析|赛事晋级|合同触发",
    ),
]


CONTROLS = {
    incentives: ("已知项目支出12收入38，不存在其他主体或损害，账面结余多少？", "直接扣成本为26。"),
    diffusion: (
        "甲乙丙参会门票各为3、6、9，固定补助5，没有人际影响。谁的费用被全部覆盖？",
        "补助与参与人数无关，只有甲。",
    ),
    evidence: (
        "报告A被打印三次，报告B两次，每页打印费4。全部单页，费用共多少？",
        "按印刷事件而非来源计数，5页共20。",
    ),
    timing: (
        "六个工序均由唯一一名工人串行完成，各3天，无其他等待。总工期？",
        "单资源无并行，工时相加为18天。",
    ),
    identity: (
        "三个位置各有四个候选，允许任意重复且位置间无关联。共有多少个编号串？",
        "独立选择，四的三次方为64。",
    ),
    balance: (
        "初始30，每轮固定扣4再加3，不受存量比例影响。五轮后剩多少？",
        "每轮净减1，五轮后25。",
    ),
    threshold: (
        "三档判定的漏判次数为5、2、7，不计误报与部署费用。应选哪档？",
        "只比较漏判数，选第二档。",
    ),
    cache: (
        "柜子容量无限，同一项调入后永久在场，序列ABCADA需要调入几次？",
        "每个不同符号仅首次调入，共4次。",
    ),
    leader: (
        "联合团队可统一决定两人的行动。方案甲收益(4,5)，乙(8,0)，只最大化团队总收益，选哪个？",
        "没有个体偏离或先后选择，9大于8，选甲。",
    ),
    cover: (
        "三项服务各向20、18、15名用户发信，按人次收费，重复触达也算，求总人次。",
        "重复不合并，合计53。",
    ),
    counterfact: (
        "四项证据均可单独支持结论。仅问已有多少条支持记录，不作干预。",
        "按原始记录直接计数为4。",
    ),
}


def generate(seed):
    from random import Random

    from mindsetbench.lenses import ROOT, read

    bank = read(ROOT / "keys.jsonl")
    rng = Random(seed)
    seen = set()
    rejections = Counter()
    rows = []
    for fn, number, change, domains in FAMILIES:
        source = [x for x in bank if x["group"] == f"S{number:02}"]
        assert len(source) == 4
        for j, domain in enumerate(domains.split("|")):
            for _ in range(1000):
                pair = fn(rng)
                if not pair or not all(pair):
                    rejections["infeasible_or_trivial"] += 1
                    continue
                a, b = pair
                if a["answer"] == b["answer"]:
                    rejections["no_effect"] += 1
                    continue
                left, right = [v["answer"].split(";") for v in pair]
                if (fn in (incentives, diffusion, cache) and left[0] == right[0]) or (
                    fn is timing and left[1] == right[1]
                ):
                    rejections["same_main_decision"] += 1
                    continue
                if fn is diffusion and (
                    min(int(left[2]), int(right[2])) < 2 or "AB" in [left[0], right[0]]
                ):
                    rejections["trivial_cascade"] += 1
                    continue
                if fn is counterfact and j % 2 == 0 and all(s[1] == s[2] for s in [left, right]):
                    rejections["unique_intervention"] += 1
                    continue
                if fn is cover and j % 3 == 0 and left[-1] == right[-1] == "1":
                    rejections["unique_cover"] += 1
                    continue
                if any(p["answer"] in seen for p in pair):
                    rejections["answer_collision"] += 1
                    continue
                break
            else:
                raise ValueError((fn.__name__, j))
            donor = source[j % 4]
            ref = donor["options"][donor["oracle"]]
            schema = donor["schema"]
            if fn is packing:
                schema = "有标号间隔选择"
                ref = dict(
                    problem="六个编号工作日选两个不能相邻的日子，若每周重复，需多排除什么？",
                    solution="直线有15减5等于10对。重复时第6日与第1日也相邻，再去掉这一对剩9。",
                )
                foil = dict(
                    problem="六个编号工作日任选两个开会，无间距要求。有多少对？",
                    solution="先后选取有30种，去掉顺序重复，答案15。",
                )
            else:
                question, solution = CONTROLS[fn]
                foil = dict(problem=domain + "。" + question, solution=solution)
            for side, (item, sibling) in enumerate(((a, b), (b, a))):
                seen.add(item["answer"])
                item["problem"] = domain + "。" + item["problem"]
                rows.append(
                    dict(
                        lens=donor["lens"],
                        schema=schema,
                        group=f"PW-{number:02}",
                        pair=f"P{number:02}-{j}",
                        change=change,
                        side=side,
                        domain=domain,
                        target=item,
                        probe=sibling["answer"],
                        source=ref,
                        foil=foil,
                    )
                )
    rng.shuffle(rows)
    for i, row in enumerate(rows):
        row["key"] = f"V{i + 1:03}"
    return rows, dict(rejections)


if __name__ == "__main__":
    import argparse
    import hashlib
    import json
    from pathlib import Path

    from mindsetbench.lenses import lines

    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--out", type=Path, default=Path("artifacts/paired-v2"))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rows, rejected = generate(args.seed)
    public = []
    review = [
        "# 配对迁移 · 内部审阅稿",
        "每对仅改一个条件，各侧独立作答。仅为合成候选，不代表实测难度。",
    ]
    for row in sorted(rows, key=lambda x: (x["pair"], x["side"])):
        if not row["side"]:
            review.extend(
                [
                    f"## {row['pair']} · {row['lens']} · {row['schema']}",
                    "关键条件：" + row["change"],
                ]
            )
            for field, name in [("source", "源"), ("foil", "干扰")]:
                review.append(name + "：" + row[field]["problem"] + " " + row[field]["solution"])
        review.extend(
            [
                "### " + row["key"],
                row["target"]["problem"],
                row["target"]["solution"] + " 答：" + row["target"]["answer"],
            ]
        )
    for row in rows:
        public.extend(["## " + row["key"], row["target"]["problem"]])
    blob = lines(rows)
    manifest = dict(
        seed=args.seed,
        sha256=hashlib.sha256(blob.encode()).hexdigest(),
        targets=len(rows),
        pairs=len(rows) // 2,
        rejected=rejected,
        families=Counter(x["schema"] for x in rows),
        unique_answers=len({r["target"]["answer"] for r in rows}),
        unique_questions=len({r["target"]["problem"] for r in rows}),
    )
    files = {
        "keys.jsonl": blob,
        "review.md": "\n\n".join(review),
        "quiz.md": "\n\n".join(
            ["# 独立试题", "按提问顺序，字段用分号隔开，数字用整数或最简分数。", *public]
        ),
        "manifest.json": json.dumps(manifest, indent=2, ensure_ascii=False),
    }
    if not args.check:
        args.out.mkdir(parents=True, exist_ok=False)
    for name, body in files.items():
        dest = args.out / name
        if args.check:
            if body != dest.read_text(encoding="utf8"):
                raise ValueError(name)
        else:
            dest.write_text(body, encoding="utf8", newline="\n")
    print(files["manifest.json"])
