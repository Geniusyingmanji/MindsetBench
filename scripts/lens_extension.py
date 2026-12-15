"""Second Lenses cohort. Cross-check each solution with an alternative computation."""

# ruff: noqa: E501
from collections import Counter
from fractions import Fraction as F
from itertools import combinations, permutations, product

from lens_tasks import case, fmt


def physics(i):
    topic, gap, a, b, t = [
        ("编译器处理积压任务", 76, 14, 6, 3),
        ("车站清理候车队列", 112, 23, 9, 2),
        ("展馆消化预约", 63, 17, 8, 5),
        ("图书馆补录旧档", 97, 21, 11, 4),
    ][i]
    start = gap + b * t
    m = next(j for j in range(500) if j * a >= gap + b * (j + t))
    yield case(
        f"{topic}。已有{gap}项，每小时均匀新增{b}项，{t}小时后才开始以每小时{a}项处理。按连续流计，现在是第0小时，问到清空的精确时长，以及若只在整点检查最早第几小时发现清空（之后保持清空）？",
        "移动参照与观测离散化",
        fmt(t + F(start, a - b), t + (start + a - b - 1) // (a - b)),
        fmt(F(gap + a * t, a - b), m + t),
        f"开工前有{start}项，开工后每小时净消化{a - b}项，最后只对检查时刻进位。",
    )
    topic, x, q, b, n = [
        ("积分账户", 80, 2, 9, 4),
        ("在线课程活跃度", 9, 3, 8, 3),
        ("动态缓存权重", 112, 4, 12, 3),
        ("城市宣传触达指数", 65, 5, 18, 2),
    ][i]
    v = x
    fixed = F(b * q, q - 1)
    for _ in range(n):
        v = F(v, q) + b
    yield case(
        f"{topic}初值{x}。每轮先缩减到原值的1/{q}，再加{b}，不取整。求第{n}轮结束值，以及若规则不变最终趋近的值。",
        "衰减与恒定补给",
        fmt(v, fixed),
        fmt(
            fixed + F(x - fixed, q**n),
            next(F(j, q - 1) for j in range(500) if F(j, q - 1) * (1 - F(1, q)) == b),
        ),
        f"稳定值{fixed}，偏离稳定值的部分每轮除以{q}。",
    )
    topic, k, dim, cost, ratio = [
        ("剧场的地面观众区和出口边长", 3, 2, 1, 7),
        ("三维档案的数据量与截面带宽", 4, 3, 2, 5),
        ("城市服务人口与固定服务点数", 2, 2, 0, 13),
        ("体素渲染工作量与并行处理器数", 3, 3, 1, 4),
    ][i]
    yield case(
        f"{topic}分别代表需求和容量。统一把线性尺寸放大到{k}倍，需求按尺寸的{dim}次方、容量按{cost}次方变化，原需求与容量之比为{ratio}。求新比值、至少增设多少套等同于放大后容量的设备才能回到原比值（已有一套也计入总能力，但不计入增设数）。",
        "尺度指数差",
        fmt(ratio * k ** (dim - cost), k ** (dim - cost) - 1),
        fmt(F(ratio * k**dim, k**cost), next(n for n in range(100) if (1 + n) * k**cost >= k**dim)),
        f"需求和容量倍率相除得{k ** (dim - cost)}。",
    )
    name, steps = [
        ("舞台定位", [(4, 9), (-1, -3), (5, 0)]),
        ("港口测绘", [(-6, 2), (9, -11), (2, -3)]),
        ("绘图程序", [(12, -3), (-9, 15), (-11, 6)]),
        ("巡展导览", [(5, 7), (-10, -2), (6, -9)]),
    ][i]
    x, y = map(sum, zip(*steps, strict=True))
    s = sum((u * x + v * y) for u, v in steps)
    yield case(
        f"{name}给出依次施加的二维偏移{steps}，每对为横向、纵向带符号增量。求最后回到原点所需的横向和纵向补偿，以及这一补偿的欧氏长度平方。",
        "带符号合成与抵消",
        fmt(-x, -y, x * x + y * y),
        fmt(-sum(p[0] for p in steps), -sum(p[1] for p in steps), s),
        f"合量为({x},{y})，反向补偿后两轴都归零。",
    )


def psychology(i):
    name, miss, false, rows = [
        ("档案检索", 5, 2, [(1, 17), (4, 8), (9, 1)]),
        ("工件质检", 7, 3, [(2, 12), (6, 5), (10, 1)]),
        ("拼写纠错", 2, 5, [(0, 10), (5, 4), (11, 1)]),
        ("气象提醒", 8, 1, [(2, 22), (5, 12), (8, 0)]),
    ][i]
    costs = [a * miss + b * false for a, b in rows]
    best = min(costs)
    tab = sorted((sum([miss] * a + [false] * b), chr(65 + j)) for j, (a, b) in enumerate(rows))
    yield case(
        f"{name}有A、B、C三个阈值。回测时各自的(漏判数,误报数)为{rows}。一次漏判损失{miss}，误报损失{false}。求最优阈值字母、最小损失、若禁用首选后新增损失。并列按字母破平。",
        "不对称错误代价",
        fmt("ABC"[costs.index(best)], best, sorted(costs)[1] - best),
        fmt(tab[0][1], tab[0][0], tab[1][0] - tab[0][0]),
        f"逐行加权，三档损失为{costs}。",
    )
    topic, r, f, vals, safe = [
        ("游戏积分", 20, 2, [9, 32], 19),
        ("绩效反馈", 42, 3, [31, 65], 40),
        ("展示预算模拟", 25, 4, [20, 47], 26),
        ("排班偏好实验", 35, 2, [19, 61], 33),
    ][i]

    def score(x):
        return min(x - r, (x - r) * f)

    va = F(sum(map(score, vals)), 2)
    vb = score(safe)
    yield case(
        f"{topic}的虚构评分：以{r}为参照，高出每点加1，低于每点扣{f}。A等概率得到{vals[0]}或{vals[1]}，B固定得{safe}。求A的预期评分、B评分和评分较高方案字母，平局写T。",
        "相对参照的分段计分",
        fmt(va, vb, "A" if va > vb else "B" if vb > va else "T"),
        fmt(
            F(vals[1] - r - f * (r - vals[0]), 2),
            (safe - r) * (f if safe < r else 1),
            "ABT"[(va < vb) + 2 * (va == vb)],
        ),
        "先逐结果计算相对得失，再平均。",
    )
    topic, v, w = [
        ("讲座提示", [8, 2, 5, 9], [5, 1, 2, 4]),
        ("节目预告", [3, 10, 7, 4], [6, 2, 1, 3]),
        ("展签段落", [9, 8, 3, 5], [2, 1, 6, 4]),
        ("操作说明", [7, 2, 10, 6], [4, 3, 1, 5]),
    ][i]

    def total(p):
        return sum(a * b for a, b in zip(p, w, strict=True))

    best, p = max((total(a), a) for a in permutations(v))
    order = sorted(range(4), key=w.__getitem__)
    text = "".join("ABCD"[v.index(x)] for x in p)
    placed = [""] * 4
    for j, x in zip(order, sorted(v), strict=True):
        placed[j] = "ABCD"[v.index(x)]
    yield case(
        f"{topic}有A至D四项，重要度依次{v}。实验给定四个展示位置的回忆权重{w}，总分为每项重要度乘所在位置权重再相加。各项出现一次。答最优顺序串、最高分和相对ABCD原序的增量。",
        "位置权重与重排",
        fmt(text, best, best - total(v)),
        fmt(
            "".join(placed),
            sum(a * b for a, b in zip(sorted(v), sorted(w), strict=True)),
            sum((a - b) * c for a, b, c in zip(p, v, w, strict=True)),
        ),
        "重要度和位置权重同序配对，交换任一逆序对都会增分。",
    )
    name, x, rate, events = [
        ("推荐兴趣值", 10, 2, [4, 8, 16]),
        ("配送时间预期", 18, 3, [9, 12, 30]),
        ("游戏难度估计", 4, 4, [8, 5, 17]),
        ("翻译质量预期", 11, 3, [17, 8, 20]),
    ][i]

    def update(seq):
        y = x
        for e in seq:
            y += F(e - y, rate)
        return y

    def check(seq):
        p = F(rate - 1, rate)
        return x * p**3 + sum(F(e, rate) * p**j for j, e in enumerate(seq[::-1]))

    yield case(
        f"{name}初始{x}，每次只修正实际值与当前估计差额的1/{rate}。依次收到{events}。求原顺序与完全反序下的最终估计。",
        "预测误差的序列更新",
        fmt(update(events), update(events[::-1])),
        fmt(check(events), check(events[::-1])),
        "旧信息的权重每轮衰减，故不能对原始观察取简单平均。",
    )


def computing(i):
    topic, s, n = [
        ("图书展台", "ABACDBADE", 3),
        ("候场区", "ABCBDEBACF", 3),
        ("排练备忘栏", "ACADECDABCA", 2),
        ("翻译术语窗", "ABCDAEBCFDAC", 4),
    ][i]
    stack = []
    miss = 0
    for x in s:
        if x in stack:
            stack.remove(x)
        else:
            miss += 1
        stack = [x, *stack][:n]

    def recent(prefix):
        return "".join(dict.fromkeys(prefix[::-1]))[:n]

    yield case(
        f"{topic}只留最近用过的{n}项。初始空，依次请求{s}，命中立即刷新，未命中则调入并在必要时逐出最久没用的项。求调入次数、末态从最近到最旧的字母串。",
        "有限容量最近访问",
        fmt(miss, "".join(stack)),
        fmt(sum(v not in recent(s[:j]) for j, v in enumerate(s)), recent(s)),
        f"按每项最后一次出现的位置排序，保留前{n}个。",
    )
    ctx, s, vals = [
        ("票务重试", "ABACBDE", [7, 7, 4, 8, 2]),
        ("货单重发", "ACBCDEDA", [9, 3, 9, 7, 6]),
        ("比赛计分", "BECDACEAA", [8, 8, 1, 3, 4]),
        ("公益工时", "ADCBDEEEB", [5, 2, 4, 4, 3]),
    ][i]
    counts = Counter(s)
    real = sum(vals)
    raw = sum(vals["ABCDE".index(x)] for x in s)
    yield case(
        f"{ctx}的事件ID按到达顺序为{s}。A至E分值为{vals}。每个ID只记首次，分值相同的不同ID仍分别记。求真实合计、按消息逐条记会多计多少、只按分值去重会少计多少。",
        "按事件身份消重",
        fmt(real, raw - real, real - sum(set(vals))),
        fmt(
            sum(vals[j] for j in range(5) if "ABCDE"[j] in counts),
            sum((counts[x] - 1) * v for x, v in zip("ABCDE", vals, strict=True)),
            sum(v * (vals.count(v) - 1) for v in set(vals)),
        ),
        "按ID保留首项，而不是按其内容合并。",
    )
    ctx, old, opts = [
        ("灯光短码", ["00", "101", "111"], ["0", "010", "11", "100", "1010"]),
        ("广播提示", ["01", "11", "000"], ["001", "10", "011", "1", "0011"]),
        ("盲文模拟", ["001", "10", "110"], ["00", "01", "111", "000", "101"]),
        ("舞台口令", ["0", "110", "1011"], ["11", "101", "111", "100", "01"]),
    ][i]

    def ok(words):
        return all(not a.startswith(b) for a, b in permutations(words, 2))

    good = [chr(65 + j) for j, x in enumerate(opts) if ok([*old, x])]
    cap = max(n for n in range(6) if any(ok([*old, *xs]) for xs in combinations(opts, n)))

    def brute(code):
        return len(
            {w + tail for w in code for tail in map("".join, product("01", repeat=4 - len(w)))}
        ) == sum(2 ** (4 - len(w)) for w in code)

    yield case(
        f"{ctx}已有{old}，可增设A至E依次{opts}。不许一个合法码是另一个码的开头。按字母升序连写能单独增设的候选，并求最多能同时新增几个。",
        "前缀冲突与选择",
        fmt("".join(good), cap),
        fmt(
            "".join(c for c, x in zip("ABCDE", opts, strict=True) if brute([*old, x])),
            max(n for n in range(6) for xs in combinations(opts, n) if brute([*old, *xs])),
        ),
        f"逐项检查新旧码双向前缀，再在{good}中排除新增码相互冲突。",
    )
    ctx, x, batches = [
        ("积分结算", 8, [[5, -15], [3, -2], [-5, 7]]),
        ("虚拟仓库", 11, [[-6, 3], [-10, 11], [5, -4]]),
        ("排练时长账户", 6, [[4, -11, 2], [7, -3], [-2, -9]]),
        ("配额簿", 13, [[-8, -8, 7], [1, -9], [4, 1]]),
    ][i]
    y = x
    kept = ""
    for j, b in enumerate(batches):
        if min(y + sum(b[:u]) for u in range(1, len(b) + 1)) >= 0:
            y += sum(b)
            kept += "ABC"[j]
    z = x
    ids = ""
    for j, b in enumerate(batches):
        prev = z
        for v in b:
            z += v
            if z < 0:
                z = prev
                break
        else:
            ids += "ABC"[j]
    yield case(
        f"{ctx}初始{x}，三组变更A至C依次为{batches}。组内逐步相加，一旦为负就撤销整组并跳过本组剩余动作，下一组继续。求最终余额和成功组的字母串。",
        "原子提交",
        fmt(y, kept),
        fmt(z, ids),
        "每组开始保存快照，检查最小前缀余额，而非仅看组末。",
    )


def games(i):
    ctx, table = [
        ("接口标准", [(4, 3), (1, 1), (0, 2), (3, 4)]),
        ("错峰开演", [(1, 0), (6, 3), (2, 7), (0, 1)]),
        ("展位选择", [(5, 4), (4, 7), (7, 2), (6, 5)]),
        ("频道协商", [(8, 5), (6, 4), (4, 3), (3, 1)]),
    ][i]
    labels = ["AX", "AY", "BX", "BY"]
    stable = [j for j, (a, b) in enumerate(table) if a >= table[j ^ 2][0] and b >= table[j ^ 1][1]]

    def ok(j):
        return not any(
            label[t] == labels[j][t] and table[k][1 - t] > table[j][1 - t]
            for t in range(2)
            for k, label in enumerate(labels)
        )

    chosen = min(stable, key=lambda j: -sum(table[j]))
    other = max((sum(table[j]), -j) for j in range(4) if ok(j))
    yield case(
        f"{ctx}中甲选A或B，乙选X或Y，同时决定。AX、AY、BX、BY的(甲收益,乙收益)依次为{table}。双方只求自身收益。找出任何一方单独改选都不能获益的纯组合。答组合总数、其中合计收益最高的组合代码和合计收益，同分取字典序最早。",
        "纯策略单边偏离",
        fmt(len(stable), labels[chosen], sum(table[chosen])),
        fmt(sum(map(ok, range(4))), labels[-other[1]], other[0]),
        f"逐格检查另一个同行和同列选择，保留{[labels[j] for j in stable]}。",
    )
    ctx, leaf = [
        ("联合制片", [(8, 1), (4, 5), (7, 6), (1, 2)]),
        ("校际合作", [(4, 2), (7, 4), (9, 3), (3, 7)]),
        ("场地议价", [(6, 4), (11, 1), (3, 2), (9, 8)]),
        ("课程联办", [(12, 5), (2, 3), (15, 2), (8, 4)]),
    ][i]
    follow = [max(range(j, j + 2), key=lambda x: leaf[x][1]) for j in (0, 2)]
    w = max(follow, key=lambda j: leaf[j][0])
    v = max([max(leaf[j : j + 2], key=lambda x: x[1]) for j in (0, 2)])
    yield case(
        f"{ctx}中甲先选A或B，乙看见后选X或Y。AX、AY、BX、BY的(甲收益,乙收益)为{leaf}，双方只最大化自己的收益且知道全部规则。答最终两字母组合、甲收益、乙收益。",
        "序贯最优反应",
        fmt(labels[w], *leaf[w]),
        fmt(labels[leaf.index(v)], *v),
        f"乙对A与B分别选{labels[follow[0]][1]}、{labels[follow[1]][1]}，甲比较诱导出的收益。",
    )
    ctx, a, b = [("球赛防守", 6, 9), ("竞猜布阵", 7, 4), ("棋盘守区", 5, 12), ("竞赛选题", 8, 6)][i]
    p = F(b, a + b)
    v = a * p
    best = max((min(j * a, (a + b - j) * b), j) for j in range(a + b + 1))
    yield case(
        f"{ctx}中甲私下随机选左或右，对手知道分布但看不到本次结果并可自由选一侧。两者均选左时甲得{a}，均选右时甲得{b}，不同得0。对手最小化甲得分。求甲最大化保底期望的左侧概率、保底期望。",
        "两策略混合",
        fmt(p, v),
        fmt(F(best[1], a + b), F(best[0], a + b)),
        f"两条直线{a}p和{b}(1−p)在交点两侧分别升降，较低值在交点最大。",
    )
    ctx, n, c, b = [
        ("公共词典", 6, 9, 2),
        ("志愿清扫", 8, 7, 3),
        ("社区共修", 5, 11, 4),
        ("数据标注共享", 9, 10, 2),
    ][i]

    def own(contributes):
        return b * (n - 1 + contributes) - c * contributes

    yield case(
        f"{ctx}有{n}人。每人至多贡献一次，每次自己付{c}，所有人含自己各得{b}。若其余人都贡献，求我贡献相对不贡献的个人净增、所有人都贡献相对无人贡献的合计净增、让我愿意贡献所需最小外部补贴（无差异也愿意）。",
        "集体收益与私人偏离",
        fmt(b - c, n * (n * b - c), c - b),
        fmt(own(1) - own(0), n * own(1), next(s for s in range(c + 1) if own(1) + s >= own(0))),
        "个人只计自己获得的那份；总量则将每一份公共收益都计入。",
    )


def design(i):
    ctx, w, margin, size, gap = [
        ("展签", 137, 7, 15, 4),
        ("书脊贴", 165, 6, 21, 3),
        ("剧场座椅", 440, 20, 47, 5),
        ("操作键", 231, 10, 24, 6),
    ][i]
    n = (w - 2 * margin + gap) // (size + gap)
    fits = [
        w - 2 * margin - j * size - (j - 1) * gap
        for j in range(1, w + 1)
        if 2 * margin + j * size + (j - 1) * gap <= w
    ]
    yield case(
        f"{ctx}在一行排布，总宽{w}，两端各须留{margin}，每件宽{size}，相邻间距至少{gap}，均为整数单位。求最多件数、按最小间距排满后的空余量、再添一件至少需把总宽增加多少。",
        "边界与内部间隙",
        fmt(
            n, w - 2 * margin - n * size - (n - 1) * gap, 2 * margin + (n + 1) * size + n * gap - w
        ),
        fmt(len(fits), fits[-1], size + gap - fits[-1]),
        "n件只有n−1个内缝，下一件需新增一个内缝和一个件宽。",
    )
    ctx, sets, fees = [
        ("导览语言", ["ABC", "CD", "BE", "AD", "CE"], [7, 4, 3, 6, 2]),
        ("阅读辅助", ["AC", "BD", "CE", "AB", "DE"], [2, 3, 4, 6, 5]),
        ("接驳路线", ["AE", "BC", "CD", "AD", "BE"], [4, 5, 6, 8, 3]),
        ("字幕终端", ["AB", "ACD", "BE", "CDE", "AD"], [4, 7, 8, 5, 3]),
    ][i]
    choices = []
    also = []
    for flags in product([0, 1], repeat=5):
        ids = [j for j, x in enumerate(flags) if x]
        if set("".join(sets[j] for j in ids)) == set("ABCDE"):
            choices.append((sum(fees[j] for j in ids), "".join(str(j + 1) for j in ids)))
    for n in range(1, 6):
        for sub in combinations(range(5), n):
            if all(any(x in sets[j] for j in sub) for x in "ABCDE"):
                also.append((sum(fees[j] for j in sub), "".join(str(j + 1) for j in sub)))
    yield case(
        f"{ctx}须覆盖A到E五类需求。备选组件1至5覆盖{sets}，各自费用{fees}，每个最多一次。答最低费用、同费时字典序最早的升序编号串、最优组合总数。",
        "带成本集合覆盖",
        fmt(*min(choices), sum(x == min(choices)[0] for x, _ in choices)),
        fmt(*min(also), sum(x == min(also)[0] for x, _ in also)),
        "逐需求核验至少一个入选组件提供服务，禁止用重复覆盖抵扣遗漏。",
    )
    ctx, goal = [
        ("场馆指引", "101101"),
        ("数码展牌", "011100"),
        ("触感图案", "111010"),
        ("音轨编辑", "010011"),
    ][i]
    masks = ["110000", "011000", "001100", "000110", "000011", "100000"]
    programs = []
    for flags in product([0, 1], repeat=6):
        out = "".join(
            str(sum(int(mask[j]) * f for mask, f in zip(masks, flags, strict=True)) % 2)
            for j in range(6)
        )
        if out == goal:
            programs.append("".join(chr(65 + j) for j, on in enumerate(flags) if on))
    check = []
    for j in reversed(range(6)):
        if int(goal[j]) != (sum(int(masks[n][j]) for n in check) % 2):
            check.append((j - 1) % 6)
    best = min(programs, key=lambda x: (len(x), x))
    yield case(
        f"{ctx}从000000开始，要改成{goal}。A至F的掩码为{masks}，每次只翻转1所在位。每种操作最多一次。求最少次数及按字母升序连写的操作集合。",
        "最少翻转修补",
        fmt(len(best), best),
        fmt(len(check), "".join(chr(65 + n) for n in sorted(check))),
        "从最右格向左回代，每格剩余差异由唯一尚未决定的操作处理，最左格用F补齐。",
    )
    ctx, pairs = [
        ("器材选型", [(5, 8), (4, 7), (6, 7), (9, 10), (8, 8)]),
        ("字体方案", [(4, 4), (6, 6), (2, 5), (7, 5), (9, 9)]),
        ("界面布局", [(3, 8), (4, 8), (7, 10), (6, 9), (2, 3)]),
        ("展台打样", [(5, 6), (2, 4), (8, 5), (4, 3), (3, 4)]),
    ][i]
    keep = [
        j
        for j, (c, v) in enumerate(pairs)
        if not any(a <= c and b >= v and (a, b) != (c, v) for a, b in pairs)
    ]
    frontier = []
    top = -1
    for j in sorted(range(5), key=pairs.__getitem__):
        if pairs[j][1] > top:
            frontier.append(j)
            top = pairs[j][1]

    def label(ids):
        return "".join("ABCDE"[j] for j in sorted(ids))

    yield case(
        f"{ctx}A至E的(代价,可读性)依次为{pairs}。若有另一方案代价不高且可读性不低，并至少一项严格更好，就淘汰该项。求保留字母串（升序）和保留项中最高可读性减最低可读性。",
        "非支配前沿",
        fmt(label(keep), max(pairs[j][1] for j in keep) - min(pairs[j][1] for j in keep)),
        fmt(label(frontier), top - pairs[frontier[0]][1]),
        "按代价递增扫描，保留打破先前可读性纪录的方案。",
    )


def philosophy(i):
    topic, states = [
        ("借阅资格", ["00", "01", "11"]),
        ("学分认可", ["00", "10", "11"]),
        ("稿件授权", ["00", "11"]),
        ("展项开放", ["01", "10", "11"]),
    ][i]
    s = set(states)

    def flag(p):
        return "Y" if p else "N"

    yield case(
        f"{topic}规则允许的所有情况为{states}，首位P次位Q，1真0假。依次判断P是否为Q的必要条件、是否为充分条件，并列出P推出Q的反例状态，没有写X。判断用Y或N。",
        "双向蕴含",
        fmt(flag("01" not in s), flag("10" not in s), "10" if "10" in s else "X"),
        fmt(
            flag(all(a >= b for a, b in states)),
            flag(all(a <= b for a, b in states)),
            next((v for v in states if v[0] > v[1]), "X"),
        ),
        "必要看Q真P假，充分看P真Q假。",
    )
    topic, edges, excl = [
        ("编辑承诺", "AB BC CD", "AD"),
        ("版本假说", "AB AC", "BC"),
        ("制度条款", "AC BC CD", "BD"),
        ("档案证词", "BA CA AD", "CD"),
    ][i]

    def closure(assumed):
        x = set(assumed)
        for _ in range(4):
            x.update(b for a, b in edges.split() if a in x)
        return not set(excl) <= x

    worlds = [
        set(z for z, v in zip("ABCD", flags, strict=True) if v)
        for flags in product([0, 1], repeat=4)
    ]
    valid = [
        w
        for w in worlds
        if all(a not in w or b in w for a, b in edges.split()) and not set(excl) <= w
    ]
    impossible = "".join(x for x in "ABCD" if not closure(x))
    yield case(
        f"{topic}有四个命题A至D。XY表示X真则Y真，规则{edges}，另有{excl}不能同真。没有其他约束。求相容赋值数（含全假），以及所有不可能成立的命题字母串（升序）。",
        "假设检验与矛盾闭包",
        fmt(len(valid), impossible),
        fmt(
            sum(closure(w) and all(b in w for a, b in edges.split() if a in w) for w in worlds),
            "".join(x for x in "ABCD" if not any(x in w for w in valid)),
        ),
        "逐项假设为真并沿规则传播，同时触发互斥双方则假设不可能。",
    )
    ctx, patterns, obs = [
        ("方言分支", ["01101", "01010", "01111", "00000"], "01"),
        ("地层解释", ["11001", "11100", "11101", "10101"], "11"),
        ("作品归属", ["10011", "10111", "10001", "10110"], "10"),
        ("成像理论", ["00001", "00010", "00011", "01010"], "00"),
    ][i]
    valid = [s for s in patterns if s.startswith(obs)]

    def codes(ids):
        return "".join(str(j + 1) for j in ids)

    opts = [
        (n, codes(cols))
        for n in range(4)
        for cols in combinations(range(2, 5), n)
        if len({tuple(s[j] for j in cols) for s in valid}) == len(valid)
    ]
    check = min(
        (sum(f), codes([j + 2 for j, v in enumerate(f) if v]))
        for f in product([0, 1], repeat=3)
        if all(
            any(t and a[j + 2] != b[j + 2] for j, t in enumerate(f))
            for a, b in combinations(valid, 2)
        )
    )
    yield case(
        f"{ctx}的四个假说对五次无误观测分别预测{patterns}。前两次实测{obs}，其余尚未做。求剩余假说数、一次选定后必能唯一识别假说的最少追加观测数、字典序最早的追加序号串（从1起升序）。",
        "区分全部相容模型",
        fmt(len(valid), *min(opts)),
        fmt(sum(s[:2] == obs for s in patterns), *check),
        f"前两位过滤后为{valid}，其余列只需能够分开这些行。",
    )
    ctx, expr, actual = [
        ("停运判定", "A或(B且C)", "111"),
        ("录用决定", "(A或B)且C", "101"),
        ("亮灯记录", "(A且B)或C", "110"),
        ("资格审核", "A且(B或C)", "111"),
    ][i]

    def result(s):
        a, b, c = s
        return [a or (b and c), (a or b) and c, (a and b) or c, a and (b or c)][i]

    x = list(map(int, actual))
    outcomes = []
    for j in range(3):
        y = x.copy()
        y[j] = 0
        outcomes.append(result(y))
    mins = [
        j
        for j in range(1, 4)
        if any(
            not result([v * (n not in ix) for n, v in enumerate(x)])
            for ix in combinations(range(3), j)
        )
    ]
    terms = [["A", "BC"], ["AC", "BC"], ["AB", "C"], ["AB", "AC"]][i]
    true = {n for n, v in zip("ABC", x, strict=True) if v}
    active = [set(t) for t in terms if set(t) <= true]
    smallest = min(
        n
        for n in range(4)
        for sub in combinations(true, n)
        if all(term.intersection(sub) for term in active)
    )
    yield case(
        f"{ctx}满足输出={expr}，初始ABC依次为{actual}，1真0假。分别独立把A、B、C设为0，其他保留原值。将三次输出连成位串；再求同时最少关闭几个当前为真的输入才令输出为0。",
        "反事实重算与冗余原因",
        fmt("".join(map(str, outcomes)), min(mins)),
        fmt("".join(str(int(any(v not in term for term in active))) for v in "ABC"), smallest),
        "先分别干预单个输入，再找同时击中所有活跃充分路径的最小集合。",
    )


EXTRA = (physics, psychology, computing, games, design, philosophy)

# Competing objectives for the same kind of observation. The given numbers are independent.
RIVALS = """已有30项，每小时均匀新增5项，但设备停机。4小时后共有多少项？|只累计输入，30加20为50。|若只在整点检查且设备每小时处理4项，开工前12项、不再新增，几小时清空？|固定批量12除4为3。
初值10，每轮先加4再缩减到一半，一轮结束值是多少？|按给定次序运算为7。|初值10，每轮加4，不取整。五轮结束值？|无比例损耗，结果30。
原需求与容量之比为5，需求和容量同时增加10%，新比值？|分子分母同乘同一个数，仍为5。|统一把线性尺寸放大到3倍，原长12，求新长度。|单一长度直接乘3得36。
二维偏移依次向东3向北4，累计行程？|两段相加为7。|每次只能沿一条轴移动一个单位，到点(3,4)最少几步？|曼哈顿距离为7。
三档阈值各测20次，依次漏判2、1、4次。只按漏判数排序，最好是哪档？|第二档只漏1次。|任一误报和一次漏判代价都为1，漏判2误报3，求总损失。|错误总数为5。
实际结果为18、22，概率相同。只报原始均值，是多少？|均值20。|以20为参照，只问结果16低于参照多少点？|差4点，无须考虑主观权重。
四项重要度依次为4、1、5、2，位置固定不变，若权重都为2，求总分。|加总12再乘2得24。|四个展示位置仅首位可调，其余保持原顺序，首位有几种选法？|每项都可在首位，四种。
初始估计10，每次把之前估计直接替换为实际值，连续观察6、9，最终估计？|只保留最后一次，得9。|依次收到5、8、11，若只取三个实际值的算术均值，是多少？|等权相加除3得8。
只留两项，初始空，依次请求ABAC，命中不刷新，未命中按进入次序逐出。最后剩谁？|A最先进入，保留B和C。|容量足够，依次请求ABAC，求不同项目数量。|不发生逐出，共三项。
事件ID为ABAC，每次请求都计分，A至C分值分别2、3、4，合计多少？|逐次累加为11。|仅按分值去重，记录5、5、2、2，分值合计多少？|只计两个不同数值，得7。
合法码固定为三位，已有000和101，最多能同时新增几个三位码？|总共八种，余六种。|只禁止完全重复，已有01，能否增设010？|不是同一个码，可以增设。
初始余额6，依次加5扣12，失败只撤销单步。最终余额？|保留成功的加款，剩11。|三组变更先合并再一次入账，净变更为−2，初始8，最终多少？|只看总差，得6。
双方收益依次为(1,3)和(4,1)，只问合计收益最高者。|第二项总和5。|甲固定不改选，乙在收益2和6中选哪项？|只看乙的两项，选6。
甲能直接指定最终组合，自己的四项收益为5、2、7、9，最高多少？|没有后手，选9。|乙固定选X，甲在AX、BX可得3或5，应该选哪个？|选BX得5。
对手固定选左，双方均选左时甲得6，否则0。甲如何选？|直接选左。|两人各自等概率选左或右且独立，均选左的概率？|相乘得1/4。
每人同时贡献一次，贡献者独得5且自己付3，个人净增？|没有外溢，得2。|四个人把已有的12分平分，每人得多少？|直接平均为3。
每件宽度20已含固定间隔，100宽最多件数？|按完整单元相除得5。|一行排布两件各宽20，无两端留白，间距可忽略，总宽多少？|只加两件得40。
五个组件各有两类需求，允许重复计数，覆盖次数共几次？|各项相加为10。|备选组件费用1、2、3，预算3，不考虑覆盖，最多买几种？|可买最便宜两种。
每次翻转单独一位，从0000变成1011，最少次数？|差异位有3个，各翻一次。|若允许一次同时重写六位，从000000到111100要几次？|直接写入只需一次。
代价分别2、3、4且都满足性能门槛，只保留代价最低者，选哪个？|选第一项。|可读性分别4、7、9，不考虑代价，最大差多少？|最大减最小为5。
首位P次位Q，状态11是否满足P推出Q？|当前两者都真，满足。|已知状态00与11，求Q为真的状态数。|只有11，共一个。
只有甲推出乙，已知甲真，乙真假？|按单条蕴含推出乙真。|四个命题互不约束，求赋值数。|每项两种，得16。
四个假说均能解释前两次实测，问仍有几项相容？|全都相容，共四项。|观测已固定为前三次，五次中还有几次未做？|剩两次，无须选择观测组合。
输出为A且B，初始两者都真，问只切断A后的输出。|代入为0。|初始ABC为101，不看输出逻辑，求为真的输入数量。|按位计数为2。"""


TOPICS = """编译器 车站 展馆 图书馆
积分账户 在线课程 缓存权重 宣传指数
剧场扩容 三维档案 城市规划 体素渲染
舞台定位 港口测绘 绘图程序 巡展导览
档案检索 工件质检 拼写纠错 气象提醒
游戏积分 绩效反馈 展示预算 排班偏好
讲座提示 节目预告 展签段落 操作说明
推荐兴趣 配送时间 游戏难度 翻译质量
图书展台 候场区 备忘栏 术语窗
票务重试 货单重发 比赛计分 公益工时
灯光短码 广播提示 盲文模拟 舞台口令
积分结算 虚拟仓库 排练时长 配额簿
接口标准 错峰开演 展位选择 频道协商
联合制片 校际合作 场地议价 课程联办
球赛防守 竞猜布阵 棋盘守区 竞赛选题
公共词典 志愿清扫 社区共修 数据标注
展签 书脊贴 剧场座椅 操作键
导览语言 阅读辅助 接驳路线 字幕终端
场馆指引 数码展牌 触感图案 音轨编辑
器材选型 字体方案 界面布局 展台打样
借阅资格 学分认可 稿件授权 展项开放
编辑承诺 版本假说 制度条款 档案证词
方言分支 地层解释 作品归属 成像理论
停运判定 录用决定 亮灯记录 资格审核"""


def rivals(idx, variant):
    q, a, s, b = RIVALS.splitlines()[idx].split("|")
    topic = TOPICS.splitlines()[idx].split()[variant]
    return [dict(problem=topic + "：" + text, solution=sol) for text, sol in [(q, a), (s, b)]]
