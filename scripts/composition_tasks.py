"""Finite decision problems. Switches a/b enable one mechanism at a time."""

# ruff: noqa: E501
from itertools import combinations, permutations, product
from math import prod


def pairs(n):
    return list(combinations(range(n), 2))


def draw(r, n, hi=20):
    return [r.randint(1, hi) for _ in range(n)]


def cascade(r):
    edges = r.sample(pairs(7), r.randint(9, 15))
    need = draw(r, 7, 3)
    values = draw(r, 7)
    rent = draw(r, 7, 25)
    q = f"七个站点的双向联系为{edges}。首轮选两个站点先加入。其余站点每轮同时检查上轮结束时已加入的邻居数，达到各自门槛{need}即加入，不退出，直至稳定。各站加入一次带来价值{values}。只有首选的两站须放弃原有项目，放弃的收益分别按{rent}扣除。求净价值最高的起始组合。"

    def score(p, a, b):
        active = set(p)
        if a:
            for _ in range(7):
                old = active.copy()
                active.update(
                    j
                    for j in range(7)
                    if sum(j in e and bool(old.intersection(e)) for e in edges) >= need[j]
                )
                if old == active:
                    break
        gain = sum(values[j] for j in active)
        cost = sum(rent[j] for j in p) * b
        return gain - cost, f"稳定成员{sorted(active)}，收益{gain}，放弃{cost}"

    return q, pairs(7), score


def coverage(r):
    sets = [sorted(r.sample(range(6), r.randint(2, 4))) for _ in range(7)]
    value = draw(r, 6)
    harm = draw(r, 7, 15)
    q = f"七个服务站分别覆盖以下群体编号：{sets}。每个群体首次覆盖的公共价值为{value}，多站覆盖同一群体只算一次。站点产生的邻里干扰损失依次为{harm}，不同站的损失要累加。必须开两站，求社会净增最大的组合。"

    def score(p, a, b):
        ids = [j for s in p for j in sets[s]]
        gain = sum(value[j] for j in (set(ids) if a else ids))
        loss = b * sum(harm[s] for s in p)
        return gain - loss, f"触达记录{ids}，计入价值{gain}，真实损害{loss}"

    return q, pairs(7), score


def cache(r):
    trace = draw(r, 18, 6)
    fee = draw(r, 6, 12)
    penalty = draw(r, 6, 13)
    q = f"六种素材编号1至6。必须选一种永久驻留，开局即在，另有两个空的临时位。请求序列{trace}。临时区命中会刷新，未命中调入，满时逐出最久未使用者；驻留项不碰临时区。按素材号调入一次花{fee}，驻留项不收调入费，但挤掉其他用途的收益依次为{penalty}，只计一次。求总成本最低的驻留编号。"

    def score(p, a, b):
        buf = []
        miss = []
        pin = p[0]
        for x in trace:
            if x == pin:
                continue
            if x in buf:
                if not a:
                    continue
                buf.remove(x)
            else:
                miss.append(x)
            buf.append(x)
            buf = buf[-2:]
        cost = sum(fee[j - 1] for j in miss)
        rent = b * penalty[pin - 1]
        return -(cost + rent), f"调入序列{miss}，调入费{cost}，驻留代价{rent}"

    return q, [(j,) for j in range(1, 7)], score


def evidence(r):
    odds = draw(r, 5, 6)
    prior = r.randint(2, 12)
    tickets = []
    for _ in range(6):
        pos = r.sample(range(5), 2)
        tickets.append([*pos, r.choice(pos), r.choice(pos)])
    gain = draw(r, 6, 30)
    cost = draw(r, 6, 19)
    q = f"六个候选项目的成功先验赔率均为1:{prior}。五类渠道对成功的似然比分别{odds}。每个项目收到的报告渠道编号为{tickets}。同一项目同一渠道的重复报告为同一原件的副本，不同渠道给定成败后独立。项目成功时毛收入依次{gain}，失败收入0。启动后无论成败都要放弃另一合同，机会收益依次{cost}。必须选一个，求后验期望净收益最大的项目。"
    from fractions import Fraction

    def score(p, a, b):
        j = p[0]
        obs = tickets[j]
        ratio = prod(odds[s] for s in (set(obs) if a else obs))
        prob = Fraction(ratio, ratio + prior)
        return prob * gain[j] - b * cost[
            j
        ], f"联合似然比{ratio}，成功概率{prob}，毛收益期望{prob * gain[j]}，放弃{b * cost[j]}"

    return q, [(j,) for j in range(6)], score


def calibration(r):
    # Joint standardization of site-specific error matrices.
    mix = r.choice([10, 20, 80, 90])
    pen = r.randint(3, 8)
    rows = [[draw(r, 2), draw(r, 2)] for _ in range(6)]
    q = f"六种判别设置在两个站点的回测表为{rows}。每种设置按[甲站,乙站]排列，每站是每百次的[漏报,误报]。回测两站等量；部署时每千次有{mix * 10}次来自甲站，其余来自乙站，站内率不变。漏报每次损失{pen}，误报每次损失1。求每千次预期总损失最低的设置。"

    def score(p, a, b):
        j = p[0]
        n = mix // 10 if a else 5
        weights = [n, 10 - n]
        m, f = [
            sum(x * y for x, y in zip(col, weights, strict=True))
            for col in zip(*rows[j], strict=True)
        ]
        return -(m * (pen if b else 1) + f), f"预计漏报{m}、误报{f}，分别乘各自代价"

    return q, [(j,) for j in range(6)], score


def inventory(r):
    demands = draw(r, 6, 10)
    orders = [draw(r, 6, 8) for _ in range(6)]
    start = r.randint(2, 10)
    loss = r.randint(3, 7)
    q = f"初始库存{start}。六天需求为{demands}。六份供货合约的每日下单量为{orders}。每天早下单，次晨到货，第六日下单不计入期内到货。每晚尽力供货，缺额流失不补。每缺一件罚{loss}，每晚剩余每件收1保管费。求六天总损失最低的合同。"

    def score(p, a, b):
        stock = start
        lost = storage = 0
        for j, d in enumerate(demands):
            stock += orders[p[0]][j - int(a)] if j >= int(a) else 0
            lost += max(0, d - stock)
            stock = max(0, stock - d)
            storage += stock
        return -((loss if b else 1) * lost + storage), f"六日缺额合计{lost}，累计件夜{storage}"

    return q, [(j,) for j in range(6)], score


def audience(r):
    scores = [draw(r, 5, 9) for _ in range(5)]
    weights = r.sample(range(1, 9), 5)
    q = f"五位作者必须各出现一次。五个版位依次的注意权重为{weights}，适配分矩阵按版位行、作者列为{scores}。求每版位权重乘该位适配分再相加的最高分排法，按版位顺序输出作者号，不能复用作者。"

    def score(p, a, b):
        if b and len(set(p)) != 5:
            return None
        terms = [scores[j][v] * (weights[j] if a else 1) for j, v in enumerate(p)]
        return sum(terms), f"逐版位得分{terms}"

    # Unconstrained optimum is rowwise; include all tied row maxima for audit.
    free = product(*[[j for j, v in enumerate(row) if v == max(row)] for row in scores])
    return q, sorted(set(permutations(range(5))) | set(free)), score


def sequence(r):
    values = draw(r, 6, 30)
    f = r.randint(2, 4)
    baseline = r.randint(7, 19)
    w = r.randint(2, 5)
    from fractions import Fraction

    q = f"初始预期{baseline}。六次实际反馈依次为{values}。每轮先按实际值减当前预期给分：非负照计，负差乘{w}；再把预期向实际值移动差距的1/{f}，不取整。可且必须删去两次反馈（完全跳过，保留其他次序），求余下累计得分最大的删除组合。"

    def score(p, a, b):
        state = baseline
        terms = []
        for j, v in enumerate(values):
            if j in p:
                continue
            diff = v - state
            terms.append(diff * (w if b and diff < 0 else 1))
            if a:
                state += Fraction(diff, f)
        return sum(terms), "逐步记分" + ",".join(map(str, terms))

    return q, pairs(6), score


def families():
    # A/B source IDs refer to the published Lenses library. Override when a closer demonstration is needed.
    return [
        (
            cascade,
            9,
            5,
            "只计两个起始站",
            "不扣放弃的项目收益",
            "社团活动 城市接驳 社区互助 协作出版 开源维护 场馆联动 校园推广 联合展览 会员招募 课程试点",
        ),
        (
            coverage,
            42,
            7,
            "重复覆盖重复加分",
            "忽略对邻里的损失",
            "夜间接送 共享场地 公共演出 社区集市 垃圾回收 露天放映 公园活动 假日专线 巡回演出 图书车",
        ),
        (
            cache,
            33,
            5,
            "命中不刷新",
            "驻留没有机会成本",
            "字体渲染 影像调阅 音频采样 术语词库 视频剪辑 直播转场 零件备料 字幕导出 云端同步 电子展板",
        ),
        (
            evidence,
            14,
            5,
            "将副本作为独立证据",
            "忽略另一合同收入",
            "拍卖鉴定 合作出版 演出签约 赛事转播 版权采购 译著发行 会展策划 仓储合作 场馆招商 课程引进",
        ),
        (
            calibration,
            13,
            29,
            "用回测等权构成",
            "两类错误同价",
            "文献检索 图片去重 字幕审校 语音识别 质量抽检 需求预测 车流预报 报名复核 扫描归档 译文校对",
        ),
        (
            inventory,
            19,
            29,
            "下单当天就到货",
            "流失与保管同价",
            "餐盒配送 门店备货 赛事物料 教材供应 礼品发放 服装调配 海报补给 纸张采购 画材储备 展览手册",
        ),
        (
            audience,
            31,
            23,
            "各版位权重相等",
            "同一作者可重复",
            "选集排版 诗歌选刊 展厅导览 学术专栏 美术年鉴 阅读推荐 播客精选 社区月报 影评合辑 短篇集",
        ),
        (
            sequence,
            32,
            30,
            "不更新预期",
            "得失等权",
            "游戏反馈 试演评价 训练激励 服务体验 课程评分 阅读习惯 听力训练 产品试用 会员互动 创作练习",
        ),
        (
            portfolio,
            10,
            5,
            "以等权均值替代最坏值",
            "只看毛收益",
            "小剧场经营 旅游专线 纸媒转型 夏令营 会务外包 装帧采购 音乐节 影像授权 场地租赁 物流承包",
        ),
        (
            geometry,
            28,
            5,
            "把各自平方代价相加",
            "不计操作费用",
            "舞台定位 投影对齐 绘图修正 镜头校准 模型拼装 地图配准 机器人移位 拼版校正 建筑放样 图像拼接",
        ),
        (
            scheduling,
            18,
            11,
            "不检查前置关系",
            "忽略类型切换",
            "录音排期 装台排班 修复工序 设备调试 印刷生产 样品加工 展会布置 翻译校审 模版编译 课程录制",
        ),
        (
            archive,
            48,
            5,
            "忽略否定前提",
            "忽略撤销成本",
            "史料勘误 规则测试 文本推理 假说审计 证词核对 图录校勘 会议记录 口述史校对 剧本连贯性 资格复核",
        ),
    ]


def portfolio(r):
    states = [draw(r, 7, 24) for _ in range(4)]
    cost = draw(r, 7, 12)
    q = f"七个方案在四种市场的毛收益按市场行列出：{states}，选择后放弃的固定收入按方案号为{cost}。必须事先选一个方案。求所有市场中最差净收益最高的方案，固定收入在每种市场都须扣除。"

    def score(p, a, b):
        from fractions import Fraction

        j = p[0]
        raw = [s[j] - cost[j] * b for s in states]
        return (min(raw) if a else Fraction(sum(raw), len(raw))), f"四个市场净收益{raw}"

    return q, [(j,) for j in range(7)], score


def geometry(r):
    offsets = [(r.randint(-8, 8), r.randint(-8, 8)) for _ in range(7)]
    cost = draw(r, 7, 18)
    q = f"七个可选校正动作的带符号平面偏移为{offsets}，逐项操作费为{cost}。必须执行两个不同动作。总损失为最终合位移的欧氏长度平方加两项费用，起点在原点。求损失最低的组合。"

    def score(p, a, b):
        u, v = [offsets[j] for j in p]
        fee = sum(cost[j] for j in p) * b
        d = sum((x + y) ** 2 if a else x * x + y * y for x, y in zip(u, v, strict=True))
        return -d - fee, f"两向量{u}和{v}，位移代价{d}，操作费{fee}"

    return q, pairs(7), score


def scheduling(r):
    links = r.sample(pairs(6), 4)
    duration = draw(r, 6, 7)
    due = draw(r, 6, 22)
    switch = r.randint(3, 7)
    types = draw(r, 6, 3)
    q = f"六项任务各一次。顺序约束(前,后)为{links}。工时{duration}，截止{due}，设备类别{types}。从0串行无空闲，首项免准备，此后仅当相邻类别不同时先花{switch}切换。求各项正延期之和最小的执行序列。"

    def score(p, a, b):
        if a and any(p.index(u) > p.index(v) for u, v in links):
            return None
        t = 0
        late = []
        for ix, j in enumerate(p):
            if b and ix and types[p[ix - 1]] != types[j]:
                t += switch
            t += duration[j]
            late.append(max(0, t - due[j]))
        return -sum(late), f"按执行次序的延期{late}"

    return q, list(permutations(range(6))), score


def archive(r):
    rules = [r.sample(range(6), 3) for _ in range(8)]
    fee = draw(r, 6, 9)
    weight = draw(r, 8, 9)
    q = f"有八个结论，规则依次为{rules}。每条[u,v,w]恰在u、v均为真且w为假时成立。六个输入起初全真，须将两个不同输入设为假，各自费用为{fee}。成立结论的收益依次为{weight}。求最终总收益减干预费最大的组合。"

    def score(p, a, b):
        live = [
            j
            for j, (u, v, w) in enumerate(rules)
            if u not in p and v not in p and (not a or w in p)
        ]
        amount = sum(weight[j] for j in live)
        cost = sum(fee[j] for j in p) * b
        return amount - cost, f"成立结论{live}，计入{amount}，费用{cost}"

    return q, pairs(6), score
