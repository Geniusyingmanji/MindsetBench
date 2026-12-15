"""Each generator produces four distinct questions with an explicit numerical check."""

# ruff: noqa: E501
from fractions import Fraction as F
from itertools import combinations, permutations, product
from math import comb, gcd, prod


def fmt(*xs):
    return ";".join(map(str, xs))


def case(q, model, answer, check, why):
    if answer != check:
        raise ValueError((q, answer, check))
    return dict(problem=q, answer=answer, solution=why, model=model)


def math_tasks(i):
    q, n, d, lo = [
        ("剧院有83张可售票，团购必须每次取6张。场方至少留5张散票。", 83, 6, 5),
        ("系统积压107份日志，只允许整批清理9份，审计要求至少保留12份。", 107, 9, 12),
        ("阅览室有73份馆藏，外借箱限装满8份才可运走，馆内须留10份。", 73, 8, 10),
        ("轨道车初载96箱，沿途每站只能卸满7箱或不卸，终点必须带回至少9箱，站数足够。", 96, 7, 9),
    ][i]
    steps = (n - lo) // d
    feasible = [(n - j * d, j) for j in range(n + 1) if n - j * d >= lo]
    yield case(
        q + "求最少剩余量及达到它所需整批操作次数。",
        "批量不变量与下界",
        fmt(lo + (n - lo) % d, steps),
        fmt(*min(feasible)),
        f"初量和终量之差为{d}的倍数。可操作{steps}次，再多一次会越过下界。",
    )

    q, n, a, b, c, ab, bc, ac, abc = [
        ("学校核对选修课，学生", 120, 62, 53, 44, 21, 19, 17, 9),
        ("剧场清查三种票务优惠，观众", 150, 57, 61, 58, 25, 19, 24, 10),
        ("数据中心核对三个告警标签，文件", 200, 85, 94, 73, 40, 31, 29, 12),
        ("社区盘点三路通知的触达对象，住户", 160, 71, 69, 62, 24, 35, 25, 11),
    ][i]
    cells = [
        a - ab - ac + abc,
        b - ab - bc + abc,
        c - ac - bc + abc,
        ab - abc,
        bc - abc,
        ac - abc,
        abc,
    ]
    assert min(cells) >= 0 and sum(cells) <= n
    yield case(
        f"{q}共{n}。A、B、C分别覆盖{a}、{b}、{c}人或件；AB、BC、AC分别共同覆盖{ab}、{bc}、{ac}，均含三者都有的{abc}。求都没有的数量和恰有两项的数量。",
        "三集合容斥",
        fmt(n - a - b - c + ab + bc + ac - abc, ab + bc + ac - 3 * abc),
        fmt(n - sum(cells), sum(cells[3:6])),
        f"还原仅A、仅B、仅C、仅AB、仅BC、仅AC、三者共用七格为{cells}。",
    )

    ctx, n, k, stride = [
        ("鼓机循环中重拍", 10, 4, 1),
        ("刺绣环带中的红针", 12, 4, 3),
        ("跑马灯中的亮格", 14, 6, 2),
        ("定时器周期内的唤醒拍", 12, 6, 4),
    ][i]
    words = set()
    for ix in combinations(range(n), k):
        s = "".join(str(int(j in ix)) for j in range(n))
        words.add(min((s + s)[j : j + n] for j in range(0, n, stride)))
    fixed = []
    for shift in range(0, n, stride):
        g = gcd(n, shift)
        m = n // g
        fixed.append(comb(g, k // m) if k % m == 0 else 0)
    yield case(
        f"{ctx}占{n}个位置中的{k}个，其余位置全同。只允许平移{stride}的整数倍格后循环对齐，不允许翻面。求原始带编号配置数和对齐后款数。",
        "循环子群等价",
        fmt(comb(n, k), len(words)),
        fmt(fixed[0], sum(fixed) // len(fixed)),
        f"每个许可平移的不变配置数为{fixed}，取平均去重。",
    )

    ctx, caps, r = [
        ("四个实习站能接纳的人数", [4, 8, 6, 9], 5),
        ("四台服务器可容纳的作业数", [3, 6, 5, 7], 4),
        ("四个展区可挂作品数", [7, 3, 6, 9], 6),
        ("四种题型在卷上的题数上限", [8, 6, 3, 5], 5),
    ][i]
    worst = sum(min(c, r - 1) for c in caps)
    opt = max(sum(x) for x in product(*(range(c + 1) for c in caps)) if max(x) < r)
    yield case(
        f"{ctx}依次为{caps}。未知如何分配但不会超出上限。总量至少几才能保证某类达到{r}？若删掉容量最大的那类，保证条件相同，再求一次。",
        "反例容量界",
        fmt(worst + 1, worst - r + 2),
        fmt(
            opt + 1,
            max(sum(x) for x in product(*(range(min(c + 1, r)) for c in caps if c != max(caps))))
            + 1,
        ),
        f"先把每类封顶在{r - 1}。未达标总量最多{worst}，删掉最大类还要扣{r - 1}。",
    )


def economy(i):
    ctx, rev, cost, alt, sunk = [
        ("校队包下唯一场地办表演", 130, 43, [60, 93], 21),
        ("算力平台把唯一空闲时段用于渲染", 180, 58, [99, 115], 36),
        ("旧厂房改作周末集市", 107, 35, [76, 51], 18),
        ("社区把唯一礼堂用于义演", 92, 46, [35, 29], 26),
    ][i]
    net = rev - cost - max(alt)
    yield case(
        f"{ctx}，将有收入{rev}和新增成本{cost}。同一资源还可二选一出租，净收入分别为{alt}。上月已付{sunk}，任何选择都不退。求自办相对最佳替代的净增量，以及自办收入至少多少才不吃亏。",
        "增量机会成本",
        fmt(net, max(alt) + cost),
        fmt(min(rev - cost - x for x in alt), rev - net),
        "可选项目互斥，替代收益取较大者；历史付款在两侧同时抵消。",
    )

    ctx, lists, m = [
        ("两门课的助教小时", [[16, 10, 6, 3], [14, 9, 8, 2]], 5),
        ("两条线路的新增车次", [[24, 15, 8, 5], [19, 18, 11, 9]], 4),
        ("两个模型的微调轮次", [[30, 19, 12, 5], [28, 16, 14, 9]], 6),
        ("两座展厅的导览时段", [[14, 10, 6, 2], [18, 17, 15, 3]], 4),
    ][i]
    a, b = lists
    pool = sorted(a + b, reverse=True)[:m]
    j = sum(v in pool for v in a)
    v, x = max((sum(a[:x]) + sum(b[: m - x]), x) for x in range(5) if 0 <= m - x <= 4)
    yield case(
        f"{ctx}共安排{m}份，甲乙逐份额外收益分别为{a}和{b}，各最多四份，后一份必须以前一份为前提。若按第一份收益把优先一方先配满再配另一方，可能不是最优。求最优甲份数、最高总收益、上述先配满策略的损失。",
        "递减边际与前缀选择",
        fmt(j, sum(pool), sum(pool) - sum(max(a, b)) - sum(min(a, b)[: m - 4])),
        fmt(
            x, v, v - sum(a[: 4 if a[0] > b[0] else m - 4]) - sum(b[: 4 if b[0] > a[0] else m - 4])
        ),
        f"排序取前{m}个增量{pool}，递减性保证可按各自前缀实现。",
    )

    ctx, gain, harm, fee, other = [
        ("展厅延长开放", 48, 58, 14, 6),
        ("计算节点提速", 35, 19, 13, 9),
        ("港口加开夜班", 62, 80, 25, 10),
        ("学校开放操场", 28, 32, 8, 13),
    ][i]
    yield case(
        f"{ctx}使运营方在支付补偿前净增{gain}，另一方承受实际损失{harm}并获运营方转账{fee}，第三方额外受益{other}。无其他收支。求运营方最终净增、三方合计净增，以及只调补偿额时使运营方与受损方都不亏的最小非负整数补偿（不存在写X）。",
        "外部性与补偿可行性",
        fmt(gain - fee, gain - harm + other, harm if gain >= harm else "X"),
        fmt(
            gain - fee,
            sum([gain - fee, fee - harm, other]),
            next((x for x in range(gain + 1) if x >= harm), "X"),
        ),
        "补偿在两方间抵消。双方同时不亏要求补偿不小于损害且不大于运营方收益。",
    )

    ctx, a, b, q = [
        ("字幕与校对", (18, 6), (12, 3), 7),
        ("模型训练与渲染", (16, 4), (12, 6), 7),
        ("器材维护与安装", (24, 8), (20, 4), 9),
        ("翻译与编目", (15, 5), (18, 9), 11),
    ][i]
    ra, rb = a[0] // a[1], b[0] // b[1]
    x = min(q, a[1]) if ra < rb else max(0, q - b[1])
    left = a[0] + b[0] - x * ra - (q - x) * rb
    choices = [
        (a[0] * (a[1] - j) // a[1] + b[0] * (b[1] - q + j) // b[1], j)
        for j in range(a[1] + 1)
        if 0 <= q - j <= b[1]
    ]
    yield case(
        f"{ctx}由甲乙两人承担。各自全天专做第一项或第二项的产量上限为甲{a}、乙{b}。时间可分割，产量线性，第二项每人完成整数件。两人共须完成第二项{q}件。求使第一项总产量最大的甲第二项件数和第一项合计产量。",
        "比较优势与能力上限",
        fmt(x, left),
        fmt(*max(choices)[::-1]),
        f"甲乙每件第二项分别放弃{ra}、{rb}件第一项，先用低代价方，余量再补。",
    )


def social(i):
    ctx, needs = [
        ("学生社团联署", [0, 1, 1, 3, 4, 6, 6, 7]),
        ("开源项目迁移", [0, 0, 2, 3, 5, 6, 7, 8]),
        ("街区商户延长营业", [0, 1, 2, 2, 4, 4, 7, 8, 8]),
        ("巡展场馆联合承诺", [0, 0, 2, 2, 4, 5, 6, 8, 9, 9]),
    ][i]
    trace = [0]
    while True:
        active = sum(t <= trace[-1] for t in needs)
        if active == trace[-1]:
            break
        trace.append(active)
    fixed = min(j for j in range(len(needs) + 1) if sum(t <= j for t in needs) == j)
    active = set()
    rounds = 0
    for _ in needs:
        new = {j for j, t in enumerate(needs) if t <= len(active)} - active
        if not new:
            break
        active.update(new)
        rounds += 1
    yield case(
        f"{ctx}从无人参加开始，每方所需的已参加总人数依次为{needs}。每轮开始统一读取人数，达标者本轮一起加入，不退出。求最终参加人数、有新增的轮数和最终未参加数。",
        "阈值反馈闭包",
        fmt(fixed, len(trace) - 1, len(needs) - fixed),
        fmt(len(active), rounds, len(needs) - len(active)),
        f"从空集迭代得到{trace}，不再增长。",
    )

    ctx, links = [
        ("课程互助群", "AB AC BC CD DE DF EF FG"),
        ("数据同步节点", "AB BC AC AD AE EF EG FG"),
        ("村镇客运图", "AB AC AD CD DE EF EG FG GH"),
        ("作者合著网", "AB BC AC CE DE EF DF EG EH GH"),
    ][i]
    edges = links.split()
    nodes = set("".join(edges))

    def groups(skip):
        remaining = nodes - {skip}
        parts = []
        while remaining:
            p = {remaining.pop()}
            while True:
                q = p | {x for e in edges if set(e) & p for x in e if x in remaining}
                if q == p:
                    break
                p = q
            parts.append(len(p))
            remaining -= p
        return sorted(parts)

    def lost(v):
        reach = {(x, y) for e in edges if v not in e for x, y in permutations(e)}
        for h in sorted(nodes - {v}):
            reach |= {(x, y) for x in nodes for y in nodes if (x, h) in reach and (h, y) in reach}
        return sum((a, b) not in reach for a, b in combinations(nodes - {v}, 2))

    ranks = sorted((-lost(v), v) for v in nodes)
    opt = min((sum(comb(x, 2) for x in groups(v)), v) for v in nodes)
    yield case(
        f"{ctx}只含以下双向连接：{links}。暂时移除一个节点，统计剩余节点中不再能相互到达的无序对，不计移除者本人。选使此数最大者，平局选字母最早者。答节点和断开的对数。",
        "移除节点的结构中介",
        fmt(ranks[0][1], -ranks[0][0]),
        fmt(opt[1], comb(len(nodes) - 1, 2) - opt[0]),
        f"最优移除后各分量大小为{groups(opt[1])}，用总对数扣掉各分量内部对数。",
    )

    ctx, pairs = [
        ("跨班合作", [(80, 70), (30, 42)]),
        ("馆际互借", [(65, 68), (35, 46)]),
        ("异地招聘", [(54, 45), (76, 61)]),
        ("多语言社群转发", [(20, 32), (45, 43)]),
    ][i]
    (a, b), (c, d) = pairs
    yield case(
        f"{ctx}比较甲、乙两组。各组在本地随机挑选时选中同类的基线百分数及实际同类百分数分别为甲{a}和{b}、乙{c}和{d}。先报同类占比更高者（A甲B乙），再报按实际减机会基线后更高者，最后报校正后甲减乙的百分点。",
        "机会结构校正",
        fmt("A" if b > d else "B", "A" if b - a > d - c else "B", b - a - d + c),
        fmt(
            "AB"[(b, d).index(max(b, d))],
            "AB"[(b - a, d - c).index(max(b - a, d - c))],
            (b - d) - (a - c),
        ),
        f"两组超出随机机会的量为{b - a}和{d - c}。",
    )

    ctx, n, x, y, z = [
        ("班委匿名与公开投票", 60, 38, 27, 19),
        ("两轮软件订阅", 80, 42, 53, 28),
        ("展映会预选与终选", 100, 68, 59, 48),
        ("会员意向与实际续费", 120, 74, 79, 51),
    ][i]
    cells = (x - z, y - z, n - x - y + z)
    assert min(cells) >= 0
    yield case(
        f"{ctx}对齐了全部{n}个个体，前一次肯定{x}，后一次肯定{y}，其中两次均肯定{z}。不把净变化当个体变化，求肯定转否定、否定转肯定以及两次都否定的人数。",
        "成对状态转移",
        fmt(*cells),
        fmt(
            *next(
                (a, b, c)
                for a in range(n + 1)
                for b in range(n + 1)
                if z + a == x and z + b == y
                for c in [n - a - b - z]
            )
        ),
        "先从两个边际数各减交集，未出现者为全集减并集。",
    )


def statistics(i):
    ctx, values, p = [
        ("教学方案的达标率", (81, 45, 72, 52), 40),
        ("图书推荐的点击率", (34, 8, 27, 11), 60),
        ("车间的合格率", (98, 56, 90, 62), 25),
        ("两馆预约的到场率", (85, 53, 79, 66), 70),
    ][i]
    a, b, c, d = values

    def mix(u, v):
        return F(p * u + (100 - p) * v, 100)

    yield case(
        f"{ctx}均分两类人群或产品。甲方案两类百分率为{a}和{b}，乙为{c}和{d}。试点第一类分别占20%与80%。若都改用第一类占{p}%的总体，且层内率不变，求甲、乙目标百分数及甲减乙百分点。",
        "分层标准化",
        fmt(mix(a, b), mix(c, d), mix(a, b) - mix(c, d)),
        fmt(
            F(sum([a] * p + [b] * (100 - p)), 100),
            F(sum([c] * p + [d] * (100 - p)), 100),
            mix(a - c, b - d),
        ),
        "试点比例不参与新总体估计；先对每一层按目标构成重组。",
    )

    ctx, prior, lr, refs = [
        ("新闻引文", 5, [2, 3, 4], "ABACC"),
        ("监控告警", 7, [3, 4, 2], "BBCAC"),
        ("档案年代证词", 9, [4, 2, 5], "AABBC"),
        ("天文台的观测电报", 8, [2, 5, 3], "CBAAA"),
    ][i]
    true = prod(lr)
    naive = prod(lr[ord(c) - 65] for c in refs)

    def post(r):
        return F(r, prior + r)

    def sequential(seq):
        p = F(1, prior + 1)
        for c in seq:
            x = p * lr[ord(c) - 65]
            p = x / (1 - p + x)
        return p

    yield case(
        f"{ctx}支持同一命题。初始成立与不成立赔率为1:{prior}。A、B、C三个原始渠道在给定真假时独立，似然比分别{lr}。汇编中依次出现{refs}，同字母是完全相同的副本。求真实后验、误把所有条目当独立的后验。",
        "按来源更新赔率",
        fmt(post(true), post(naive)),
        fmt(sequential(dict.fromkeys(refs)), sequential(refs)),
        f"去重后似然比{true}，重复计则为{naive}，分别与先验赔率相乘后归一。",
    )

    ctx, a, b, c, d = [
        ("车站增开闸口后的排队分钟数", 34, 18, 30, 21),
        ("新缓存上线后的延迟", 75, 61, 50, 32),
        ("学校延时开放后的借阅量", 80, 131, 60, 72),
        ("博物馆夜场改版后的预约量", 240, 267, 190, 223),
    ][i]
    counter = a + d - c
    yield case(
        f"{ctx}，试点前后为{a}、{b}，未改造的参照点前后为{c}、{d}。假设未改造时变化量相同，无溢出。求试点未改造时的期末值、实际减该值的带符号效果、忽略趋势时效果估计的偏差（朴素减校正）。",
        "平行趋势反事实",
        fmt(counter, b - counter, d - c),
        fmt(b - ((b - d) - (a - c)), (b - d) - (a - c), (b - a) - ((b - d) - (a - c))),
        f"参照点变化{d - c}，应加到试点原始水平，而非直接用参照期末。",
    )

    ctx, n, v, lo, hi = [
        ("会员续订", 70, 39, 5, 20),
        ("缺失的作品鉴定", 60, 26, 8, 23),
        ("任务执行成功率", 75, 53, 4, 16),
        ("课堂出勤", 80, 62, 3, 11),
    ][i]
    vals = [v + j for j in range(101 - n) if lo <= j <= hi]
    yield case(
        f"{ctx}审计共100条，已核对{n}条，其中肯定{v}。其余记录中肯定数至少{lo}、至多{hi}。求总体肯定百分数最窄下界、上界，以及最坏情况下还须核对多少条未知记录才能把区间宽度压到4个百分点以内。",
        "缺失信息的锐界与查证",
        fmt(min(vals), max(vals), 100 - n - 4),
        fmt(
            v + lo,
            v + hi,
            next(
                j
                for j in range(101 - n)
                if max(min(hi, t + 100 - n - j) - max(lo, t) for t in range(j + 1)) <= 4
            ),
        ),
        "核对后将原有范围与已见肯定数到已见肯定数加剩余数的区间相交。最坏宽度为原宽度与剩余数的较小者。",
    )


def systems(i):
    ctx, caps, bump = [
        ("论文编辑部审稿、校对、排版", [15, 9, 11], 6),
        ("剧院检票、安检、引座", [72, 84, 56], 20),
        ("图书馆还书、消磁、上架", [22, 37, 29], 12),
        ("社区预约、签到、面谈", [47, 28, 32], 18),
    ][i]
    x = min(caps)
    new = caps.copy()
    new[caps.index(x)] += bump
    y = min(new)
    yield case(
        f"{ctx}每小时能力分别为{caps}，每件须按顺序走完三站。充足需求、站间可排队。给最慢站每小时增加{bump}的能力，求新稳态每小时完工量、真实增量和新限制站序号（从1起）。",
        "串行服务稳态",
        fmt(y, y - x, new.index(y) + 1),
        fmt(sorted(caps)[1], sorted(caps)[1] - sorted(caps)[0], caps.index(sorted(caps)[1]) + 1),
        f"改造后各站能力{new}，连续流量受最小值限制。",
    )

    ctx, a, b, c, d, e = [
        ("展览筹备", 4, 8, 6, 3, 2),
        ("联合出版", 8, 2, 5, 6, 3),
        ("跨校运动会", 6, 4, 8, 3, 4),
        ("影片发行", 3, 7, 5, 8, 4),
    ][i]
    routes = [a + c, max(a, b) + d]
    base = max(routes) + e
    new = max(a + c, max(a, b) + d - 2) + e
    yield case(
        f"{ctx}的A至E工时依次{a}、{b}、{c}、{d}、{e}天。A和B可从零同时开始；C等A，D等A与B，E等C与D。人手无限。求最短工期、只缩短D两天可节省几天、C在原排程中可推迟开工的最大天数（不影响完工）。",
        "依赖图与余量",
        fmt(base, base - new, base - e - a - c),
        fmt(
            max(a + c + e, a + d + e, b + d + e),
            base - max(a + c + e, a + d + e - 2, b + d + e - 2),
            max(routes) - a - c,
        ),
        f"汇合前C、D最早完成时刻为{routes}。缩短D后须重新取较晚者。",
    )

    ctx, n, add, use = [
        ("图书馆可借终端", 5, [2, 3, 1, 7, 6], [6, 4, 5, 3, 2]),
        ("展台可发礼品", 6, [3, 5, 1, 8, 2], [4, 8, 3, 4, 1]),
        ("剧院当日可用的通票", 3, [5, 2, 6, 1, 4], [7, 2, 4, 4, 2]),
        ("志愿站宣传册", 4, [6, 1, 2, 9, 4], [5, 6, 4, 5, 2]),
    ][i]

    def run(delay):
        stock = n
        loss = 0
        for j, x in enumerate(use):
            stock += add[j - delay] if j >= delay else 0
            loss += max(0, x - stock)
            stock = max(0, stock - x)
        return stock, loss

    s, lost_units = run(1)
    fast = run(0)[1]

    def deficit(d):
        return max([0] + [sum(use[:j]) - n - sum(add[: max(0, j - d)]) for j in range(1, 6)])

    yield case(
        f"{ctx}开局有{n}件。五天每天早上分别下单{add}，次日早上到达。每天晚上需求{use}，缺货即流失。求第五晚实存、五天累计流失、若全改成下单当晨就到可少流失多少。",
        "滞后库存递推",
        fmt(s, lost_units, lost_units - fast),
        fmt(n + sum(add[:-1]) - sum(use) + deficit(1), deficit(1), deficit(1) - deficit(0)),
        "每日先加到货，再满足需求。第五天订单未到；改为即到时须逐日重新计算。",
    )

    ctx, paths = [
        ("校园报名", ["ABC", "ADE", "AFG"]),
        ("馆藏借调", ["ABC", "CDE", "EFG"]),
        ("印刷交付", ["AB", "CD", "EF"]),
        ("会务接待", ["ABD", "BCE", "CDF", "AEF"]),
    ][i]
    nodes = sorted(set("".join(paths)))
    stops = [
        p
        for n in range(1, len(nodes) + 1)
        for p in combinations(nodes, n)
        if all(set(route) & set(p) for route in paths)
    ]
    best = len(stops[0])
    num = sum(len(x) == best for x in stops)
    alts = {frozenset(p) for p in product(*paths)}
    m = min(map(len, alts))
    yield case(
        f"{ctx}可由任一路径完成，路径清单{paths}。字符串中每个字母都是必需环节，相同字母指同一环节。最少同时停掉几个环节可使所有路径失效？这样的最小集合有几种？并给其中按升序串字典序最早者。",
        "服务链最小割集",
        fmt(best, num, "".join(stops[0])),
        fmt(
            m, sum(len(p) == m for p in alts), min("".join(sorted(p)) for p in alts if len(p) == m)
        ),
        "每条路径至少命中一个停用点，跨路径重复环节只付一次。",
    )


def humanities(i):
    ctx, condition, evidence, records = [
        ("展签", "标注原创", "具署名", "+? ?- -? ?+ ++ --"),
        ("合约", "提前终止", "已发通知", "?- +? ++ ?+ -? +-"),
        ("学分", "取得证书", "通过答辩", "-? ++ +? ?- ?- ?+"),
        ("版本", "列入正编", "有原稿", "?+ -? ?- +- +? ?-"),
    ][i]
    xs = records.split()
    sure = "".join(chr(65 + j) for j, x in enumerate(xs) if x == "+-") or "X"
    todo = "".join(chr(65 + j) for j, x in enumerate(xs) if x in ("+?", "?-"))

    def status(rec):
        hits = [
            a == "+" and b == "-"
            for a, b in product("+-", repeat=2)
            if rec[0] in ("?", a) and rec[1] in ("?", b)
        ]
        return 2 if all(hits) else int(any(hits))

    yield case(
        f"{ctx}规则：凡{condition}者必{evidence}，没有反向要求。六条记录A至F依次为 {records}，每条首位表示前件、次位表示后件，+为是、-为否、?未知。求已确认违规编号串和仍有可能违规但未确认的编号串，升序连写，空写X。",
        "蕴含的反例识别",
        fmt(sure, todo),
        fmt(
            *[
                "".join(chr(65 + j) for j, x in enumerate(xs) if status(x) == k) or "X"
                for k in [2, 1]
            ]
        ),
        "只寻找前件真且后件假；已确定合规和有待核实不可混同。",
    )

    ctx, base, p, q, r, marks = [
        ("图书借阅天数", 8, 14, 3, 1, ["P", "PQ", "PR", "Q", "-"]),
        ("展品审核时限", 12, 6, 20, 4, ["Q", "QR", "P", "-", "PQ"]),
        ("工单响应时限", 24, 16, 8, 2, ["R", "P", "PQ", "-", "PR"]),
        ("档案保管年数", 10, 18, 5, 20, ["-", "RP", "PQ", "P", "Q"]),
    ][i]
    table = {"P": p, "Q": q, "R": r}
    vals = [next((table[c] for c in "RQP" if c in x), base) for x in marks]
    check = [base] * 5
    for flag, v in table.items():
        check = [v if flag in x else prev for prev, x in zip(check, marks, strict=True)]
    yield case(
        f"虚构{ctx}默认{base}，P类为{p}，Q类为{q}，R类为{r}。多重身份按R优于Q优于P，只用一条。五条记录的标签为{marks}，横线表示无标签。求总时长及若取消Q例外后改变的记录数。",
        "冲突规则的覆盖次序",
        fmt(sum(vals), sum(v == q for v in vals)),
        fmt(sum(check), sum("Q" in m and "R" not in m for m in marks)),
        f"各项实际时长{vals}，只重算最高生效规则是Q的项。",
    )

    ctx, domains = [
        ("手稿的笔名", ["AB", "ABC", "CD", "DE", "BE"]),
        ("译文的代词", ["ABC", "BCD", "ADE", "CE", "AB"]),
        ("舞台录音的说话者", ["BC", "ACD", "DE", "ABE", "ABD"]),
        ("账册的经手人", ["AC", "CD", "ABC", "BE", "DE"]),
    ][i]
    valid = [
        "".join(p)
        for p in permutations("ABCDE")
        if all(x in g for x, g in zip(p, domains, strict=True))
    ]
    candidates = sorted("".join(p) for p in product(*domains) if len(set(p)) == 5)
    yield case(
        f"{ctx}有五处待确认。依次只可能是{domains}中的字母，已知A至E各恰出现一次。求可行指代串数量、字典序最早和最晚的串。",
        "局部语义与全局匹配",
        fmt(len(valid), valid[0], valid[-1]),
        fmt(len(candidates), min(candidates), max(candidates)),
        f"同时过滤所有位置的允许集合和不可复用条件，可行串为{valid}。",
    )

    ctx, group, fees = [
        ("版刻年代", "ABC", [2, 4, 3, 6, 1]),
        ("地方谱系", "AC", [4, 3, 2, 2, 5]),
        ("戏剧流派", "ABE", [3, 2, 4, 2, 6]),
        ("文物出处", "CD", [4, 3, 1, 4, 3]),
    ][i]
    obs = ["AB", "BC", "ADE", "ACE", "CF"]
    valid = []
    others = []
    for m in range(1, 6):
        for subset in combinations(range(5), m):
            sig = {x: tuple(x in obs[j] for j in subset) for x in "ABCDEF"}
            item = (sum(fees[j] for j in subset), "".join(str(j + 1) for j in subset))
            if all(sig[x] != sig[y] for x in group for y in "ABCDEF" if y not in group):
                valid.append(item)
            if len({(sig[x], x in group) for x in sig}) == len(set(sig.values())):
                others.append(item)
    yield case(
        f"判断{ctx}，六个候选A至F中{group}属甲，其余属乙。五项无误查证的肯定集合依次为{obs}，费用{fees}。须一次选好查证，能保证判对甲乙即可。求最小费用及并列时字典序最早的升序编号串（从1起）。",
        "按待判类别设计分离证据",
        fmt(*min(valid)),
        fmt(*min(others)),
        "逐对核查甲乙候选有无至少一个报告不同，只要求跨类分离。",
    )


GENERATORS = (math_tasks, economy, social, statistics, systems, humanities)


def contextual_foil(group, i):
    # These are separately solved questions, not wrong solutions to the target.
    names = [
        ["剧院售票", "日志清理", "馆藏外借", "轨道车卸货"],
        ["学校选修课", "票务优惠", "告警标签", "社区通知"],
        ["鼓机重拍", "刺绣环带", "跑马灯亮格", "定时器唤醒"],
        ["实习站", "服务器", "展区", "卷面题型"],
        ["校队表演", "算力渲染", "周末集市", "社区义演"],
        ["助教小时", "新增车次", "微调轮次", "导览时段"],
        ["展厅延时", "节点提速", "港口夜班", "操场开放"],
        ["字幕与校对", "训练与渲染", "维护与安装", "翻译与编目"],
        ["社团联署", "开源迁移", "商户延时", "巡展联合"],
        ["课程互助", "数据同步", "村镇客运", "作者合著"],
        ["跨班合作", "馆际互借", "异地招聘", "多语言转发"],
        ["班委投票", "软件订阅", "展映会评选", "会员续费"],
        ["教学达标", "图书推荐", "车间合格", "两馆预约"],
        ["新闻引文", "监控告警", "年代证词", "天文电报"],
        ["车站排队", "缓存延迟", "学校借阅", "夜场预约"],
        ["会员续订", "作品鉴定", "任务执行", "课堂出勤"],
        ["编辑部", "剧院", "图书馆", "志愿站"],
        ["展览筹备", "联合出版", "跨校运动会", "影片发行"],
        ["终端", "礼品", "通票", "宣传册"],
        ["校园报名", "馆藏借调", "印刷交付", "会务接待"],
        ["展签", "合约", "学分", "版本"],
        ["图书借阅", "展品审核", "工单响应", "档案保管"],
        ["手稿笔名", "译文代词", "舞台录音", "账册经手人"],
        ["版刻年代", "地方谱系", "戏剧流派", "文物出处"],
    ]
    q, a = [
        (
            "共有86件，每次最多处理7件，最后一批可不满。若全部处理，最少几批？",
            "最后允许不足额，12批最多84件，再用1批，共13批。",
        ),
        (
            "A、B、C三种渠道各产生16、14、12条记录。同一人能产生多条，系统按记录数付费，按每条2元共付多少？",
            "不按人去重，42条共84元。",
        ),
        (
            "九个固定位置选三处，控制器保留绝对编号。调整起点也会生成新配置。总计几种？",
            "每个三元素集合都不同，9选3等于84。",
        ),
        (
            "四类上限8、4、6、5，允许自行指定分配。只需存在一种安排让每类至少3个，最少总量？",
            "不是保证任意分配；各放3个，共12。",
        ),
        (
            "当期收入113，已付本期新增成本41。只审计本次收支，不纳入被放弃的订单，账面净增多少？",
            "只统计已入账部分，113减41等于72。",
        ),
        (
            "甲乙两个用途每份固定收益12和10，没有份数上限。五份如何配置使收益最高？",
            "五份全给甲，收益60。",
        ),
        (
            "运营方多赚40并向另一方补偿11。不计其他损失。两方合计净增多少？",
            "转出与转入相消，合计40。",
        ),
        (
            "现有甲乙两人，全天只做第二项分别完成6和4件，不再需要第一项。第二项总产量上限？",
            "直接加绝对产量，合计10。",
        ),
        (
            "有8人，参加意愿只取决于固定补贴。最低要求分别为0、1、1、2、4、5、7、8，补贴3。有几人愿意参加？",
            "门槛不依赖其他人，只有前四位达标。",
        ),
        (
            "双向连接为AB AC AD BC DE EF。选能直接联系最多对象者，平局取字母最早；触达几人？",
            "不考虑转发，只数相邻点。A直接连B、C、D，共3人。",
        ),
        (
            "甲乙实际同类百分数分别为60和55。只比较同类占比，不校正接触构成。差几百分点？",
            "甲比乙多5个百分点，这里不问是否偏好同类。",
        ),
        (
            "两轮问卷各有80人，分别有38人和27人肯定。无法对齐个体。只求总体肯定人数净变化。",
            "27减38为负11，不能据此推断个人转向。",
        ),
        (
            "甲两组各20人和80人，完成率分别80%与40%，只问原试点的完成率。",
            "16加32人完成，原试点48%。",
        ),
        (
            "汇编的A、B、C是给定真假后独立的新观测，原始似然比分别2、3、4，初始赔率1:2。后验概率？",
            "独立的三项都计入，后验赔率12:1，概率12/13。",
        ),
        (
            "试点前后分别20、28，参照前后15、18，只问期末两地实际差多少。",
            "期末相减为10，并未估计干预效果。",
        ),
        (
            "100条记录中核对60条，肯定33条。在已核对记录里肯定百分数多少？",
            "分母是60，得55%，不涉及缺失值。",
        ),
        (
            "三个窗口互相独立，每件业务只需经过一个窗口。每小时能力12、8、11。全部繁忙时产能多少？",
            "并行独立任务可相加，为31。",
        ),
        (
            "所有任务由同一人完成，不许并行，A、B、C各用3、5、4天且无额外等待。最短工期？",
            "工时直接相加为12天。",
        ),
        (
            "第一天早开局4件，五天的订单共18件全部已在开局到货，总需求17件。第五晚实存多少？",
            "全部先到，库存始终非负，剩5。",
        ),
        (
            "三条服务路径完全独立：AB、CD、EF。首字母所示环节同时停用，能否继续服务？",
            "每条路径都断了一环，无法服务。",
        ),
        (
            "记录规则改为前件与后件双向等价。四条记录为++、+-、-+、--，几条违规？",
            "两个方向都要求成立，两个不一致的组合都违规。",
        ),
        ("默认期限8天，P加3天，Q加4天，明确允许叠加。PQ同时命中，期限是多少？", "8加3加4得15天。"),
        (
            "三处候选分别为AB、BC、AC，允许同一名字重复出现。共有多少指代串？",
            "各处自由选择，2的三次方等于8。",
        ),
        (
            "有八个候选，必须精确确认到单个对象。每次查证可任选一半作二分，最坏至少几次？",
            "只分甲乙还不够，三次可分出8个对象。",
        ),
    ][group]
    return dict(problem=names[group][i] + "：" + q, solution=a)
