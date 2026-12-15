"""CrossMind development cases. python scripts/build_crossmind.py [--check]."""

# ruff: noqa: E501
import argparse
import json
from fractions import Fraction as F
from itertools import combinations, permutations, product
from random import Random

from crossmind_programs import PROGRAMS
from crossmind_statistics import stats

from mindsetbench.crossmind import (
    INPUTS,
    ROOT,
    expression,
    grade,
    png,
    policy,
    prompt,
    render,
    replay,
)
from mindsetbench.models.prompt import Condition
from mindsetbench.open_tasks import OpenSuite, build_open_prompt, load_open_suite

# Each entry pairs a worked source with an independently solved surface distractor.
CARDS = """最小反例|数学|要否定平方后大小不变，如何找小反例？|从相邻数跨过负区，−1小于0但平方后较大。构造谓词只需一次违反，不必全部失败。|逐项比较两个序列，何时完全相同？|必须所有位置都相等。|违反原命题的单个见证→返回最早失败的分支
根因定位|代码调试|两个错误都导致超时，只有甲改变计数器。先查超时还是计数器？|查计数器，两个假设对超时预测相同，不能分开。|体检记录中三列有两列填满，完整率？|按字段数为2/3，和诊断贡献无关。|日志分歧→区分匿名状态的检测
分而治之|编译器|如何并行修复两个写集互斥的代码块？|分别求可行补丁再合并；确认没有交叉写入后顺序无关。|两个覆盖同一格的图层先黑后白，最终颜色？|最后写入决定，为白。|写集→像素区域，独立补丁→分区重建
局部修改|校勘|只改第二段错字，如何验收？|错误位置对照原稿，其余位置逐字一致，不能只检查新字。|将整字节重置为3，原高位保留吗？|整字节赋值后只剩3。|未改段落→掩码外的位必须保留
状态回滚|会计|一笔入账随后冲销，余额应回到何值？|冲销原交易的实际增量，不冲掉期间其他已生效收入。|批次取消时整份快照恢复到哪个时刻？|整批未提交则恢复批前状态。|单笔撤销→保留独立更新
不变量发现|组合数学|每次净减少6，能否从20到3？|差17不是6的倍数，所有可达状态余数都为2。|12个任务每5个一批至少几批？|不足一批也占容量，向上取整得3。|守恒类别→判别代价可达性
对称性破缺|几何|正方形顶角加唯一标记后还允许任意旋转吗？|必须固定标记，不能把原来等价的方向继续合并。|无标记圆盘转四分之一圈后图形等价吗？|若按旋转取商，等价。|固定标记→目标朝向不可互换
多尺度建模|地图制图|城界正确但缺了桥，如何修？|先保留大区轮廓再写局部差异，反序覆盖会丢掉桥。|只需整幅图黑色比例，两幅各黑32格是否相同？|该统计量相同，位置不影响比例。|大区→底图，局部差异→小尺度补写
混杂与标准化|推荐系统|两渠道转化率10%和30%，参考流量比3:1，如何预测？|用参考流量而非采样量加权，得到15%。|门诊总计100人中20人复查，原始比例？|原样本比例为20%，不涉及外推。|渠道→风险层，参考流量→目标构成
信息价值|决策论|四种天气等可能，只有暴雨需停航，能免费问一个是非问题。问什么？|直接问是否暴雨。区分两个都可航行的天气没有行动价值。|六个版本都要唯一识别，二值观测最少几次才可能？|至少三次，因为两次只有四种报告。|行动等价→同类状态可共用叶子
延迟反馈|库存管理|库存5，已下单3但次日才到，今日需求7能交付多少？|今天只能交付5，不可将已承诺与已到货混同。|同步更新两条记录加2加3合计多多少？|同刻生效则增加5。|在途库存→尚未到期的事件
分布偏移|物流|按件抽样时大包被抽概率是小包两倍，重建包数比例怎么办？|先除以各自入样倍率再归一，样本等量则总体大包占1/3。|样本中阳性10人共40人，样本率？|直接为1/4。|入样倍率→各层记录概率
瓶颈迁移|性能分析|两段串行服务每小时能处理8、5件，把后段提至10有什么效果？|稳态上限从5到8，堵点转到前段。新增容量不能全算成产出。|独立并行窗口每小时8与5件能做多少？|若可任意分流，总计13件。|流水线→交付环节，吞吐→实际完成
多目标权衡|工程设计|甲成本低但寿命短，乙相反，能断言甲更优吗？|先定不可违背的底线，再在可行方案中说明牺牲哪一项；不能只看成本。|单纯按参加人数排名，30与40谁优先？|只看人数选40。|硬性规格→参与底线，优化目标→公开承诺
逆向建模|定位|一条证据允许甲乙，另一条允许乙丙，二者都可靠，谁可行？|取交集只剩乙，不能把每条线索独立投票。|只要求满足至少一条时有哪些候选？|取并集甲乙丙。|证据交集→上游事件候选
抽象再实例化|语言学|前缀反转极性，后缀增加强度，两者能否当成两个独立词？|先拆出词干和算子，再依次作用；操作次序由语法给出。|两个数码直接拼接2和3是什么？|十进制串23，无求值。|词素→指令字段，语法顺序→求值顺序
探索利用|研究设计|从两台仪器中挑一台，已知两台在所有可行状态下都是甲更好，还要测吗？|不用，信息无法改变行动。未决时才为能改变选择的读数花费预算。|要估计每个设备自身均值，能否完全不采乙？|不能，分别估计不同于挑选。|探索花费→查询成本，部署→选择最优设备
证据独立性|司法推理|三份证词中两份抄自同一原始笔记，有几个独立来源？|最多两个，复制不产生独立证据。|三台独立传感器各给似然比2，联合比？|条件独立时三者相乘得8。|抄件→重复报告，来源→独立读数
约束恢复|运筹学|无预算时最快路径费用12，预算9，另一条花8。如何恢复约束？|先删除不可行路径，再在可行路径内按时间比较，不能选完才标超支。|只比较耗时4与6，哪条更快？|没有额外限制时选4。|候选路径→备选方案，预算→可行边界
元认知纠错|数学证明|证明要求所有整数成立，反例只影响负数。应该如何修改？|收窄结论范围并重查剩余证明，不能只删反例或继续宣称全称。|文字中漏了标点是否一定改变结论？|单纯排版错误未必改变命题。|反例→新证据，定理范围→公开结论的边界"""


def row(k, i, track, q, answer, why, **extras):
    name, domain, problem, solution, foil, foil_sol, mapping = CARDS.splitlines()[k - 1].split("|")
    extras.setdefault("task", {})
    return dict(
        id=f"CM-{k:02}-{i + 1:02}",
        schema=name,
        track=track,
        split="dev",
        order=(k + i) % 2,
        source=dict(domain=domain, problem=problem, solution=solution),
        lure=dict(problem=foil, solution=foil_sol),
        mapping=mapping,
        question=q,
        answer=answer,
        reason=why,
        **extras,
    )


LANG = " x、y、z均为0到15的整数。只提交一个Python表达式，最多240字符、90个AST节点。允许变量x y z，整数常量0到255，括号、+ - * // % & | ^、单次比较、条件表达式。中间结果绝对值不超过2^31，不用函数调用。"


def code(k, i):
    q, good, bad, ref = PROGRAMS[k][i]
    fn = expression(good)
    old = expression(bad)
    assert all(fn(s) == ref(*s) for s in INPUTS)
    fail = [s for s in INPUTS if old(s) != fn(s)]
    assert fail
    track = "repair" if k in (4, 5, 11) else "write"
    if track == "repair":
        q += f" 错误实现：{bad}。提交修复后的完整表达式。"
    s = fail[len(fail) // 2]
    return row(
        k,
        i,
        track,
        q + LANG,
        good,
        f"反例{s}：错误式得{old(s)}，参考语义得{fn(s)}。全部4096组输入按行为判分。",
        probe=bad,
    )


def visual(k, i, files):
    rng = Random(700 * k + i)

    def rect(x, y, w, h):
        return [8 * j + t for j in range(y, y + h) for t in range(x, x + w)]

    if k == 3:
        masks = [("1", rect(x, y, 4, 4)) for x, y in [(0, 0), (0, 4), (4, 0), (4, 4)]]
        masks += [("X", rect(x, y, 2, 2)) for x, y in [(1, 1), (5, 5), (1, 5), (5, 1)]]
    if k == 7:
        masks = [
            ("X", rect(1, 1, 6, 6)),
            ("X", rect(2, 2, 4, 4)),
            ("1", rect(3, 0, 2, 8)),
            ("1", rect(0, 3, 8, 2)),
        ]
        masks += [("1", [j]) for j in (0, 7, 56, 63)]
    if k == 8:
        masks = [
            ("1", rect(0, 0, 8, 8)),
            ("0", rect(1, 1, 6, 6)),
            ("1", rect(2, 2, 4, 4)),
            ("0", rect(3, 3, 2, 2)),
            ("X", rect(0, 3, 8, 1)),
            ("X", rect(4, 0, 1, 8)),
            ("0", rect(0, 0, 2, 2)),
            ("1", rect(1, 5, 2, 2)),
        ]
    rng.shuffle(masks)
    ops = dict(zip("ABCDEFGH", masks, strict=True))
    choices = {}
    length = [3, 4, 5, 4, 5][i]
    for n in range(1, length + 1):
        for code in permutations(ops, n):
            code = "".join(code)
            image = tuple(render(ops, code))
            choices.setdefault(image, code)

    def eligible(p, seq):
        if len(seq) != length:
            return False
        if k == 7:
            return sum(p[t] for t in (0, 7, 56, 63)) == 1
        if k == 8:
            return render(ops, seq[::-1]) != list(p) and any(len(ops[c][1]) == 64 for c in seq)
        return sum(ops[c][0] == "X" for c in seq) == 2

    pool = [(p, seq) for p, seq in choices.items() if eligible(p, seq)]
    rng.shuffle(pool)
    pixels, answer = next((p, a) for p, a in pool if png(p) not in files.values())
    name = f"images/cm{k:02}-{i + 1}.png"
    files[name] = png(pixels)

    def ranges(data):
        ys, xs = zip(*(divmod(v, 8) for v in data), strict=True)
        return f"行{min(ys)}至{max(ys)}列{min(xs)}至{max(xs)}"

    desc = "，".join(key + op + "(" + ranges(pos) + ")" for key, (op, pos) in ops.items())
    q = f"从全白8×8画布复现附图，左上为行0列0，向下向右递增。忽略格线。指令如下：{desc}。字母后1涂黑、0涂白、X反色，范围含端点。每条最多用一次，提交最短字母串，任一最短解均可。"
    return row(
        k,
        i,
        "image",
        q,
        answer,
        f"从短到长枚举无重复程序，少于{length}条无法复现。验收时比较全部64格。",
        task={"ops": ops},
        pixels=list(pixels),
        image=name,
        probe=answer[:-1],
    )


def greedy(task, method):
    def branch(rows):
        if len({label for _, label in rows}) == 1:
            return rows[0][1]
        opts = []
        for j, fee in enumerate(task["fees"]):
            left = [r for r in rows if r[0][j] == "0"]
            right = [r for r in rows if r[0][j] == "1"]
            if left and right:
                separated = sum(x[1] != y[1] for x in left for y in right)
                key = [(fee, j), (abs(len(left) - len(right)), fee, j), (-F(separated, fee), j)][
                    method
                ]
                opts.append((key, j, left, right))
        _, j, left, right = min(opts)
        return [j, branch(left), branch(right)]

    return branch(task["states"])


def interact(k, i):
    rng = Random(k * 137 + i)
    for attempt in range(1000):
        fees = rng.choices([1, 2, 3, 4], k=6)
        labels = list("AAAABBBB" if k == 10 else "AAABBBCC")
        rng.shuffle(labels)
        states = [(f"{x:06b}", y) for x, y in zip(rng.sample(range(64), 8), labels, strict=True)]
        t = dict(states=states, fees=fees)
        budget, tree = policy(t)
        static = min(
            sum(fees[j] for j in combo)
            for n in range(1, 7)
            for combo in combinations(range(6), n)
            if all(
                any(a[j] != b[j] for j in combo)
                for (a, x), (b, y) in combinations(states, 2)
                if x != y
            )
        )
        if static > budget and budget >= 4 and all(isinstance(s, list) for s in tree[1:]):
            alternatives = [greedy(t, j) for j in range(3)]
            greedy_costs = [replay(t, p) for p in alternatives]
            if min(greedy_costs) > budget:
                candidates = attempt + 1
                break
    else:
        raise RuntimeError("no adaptive instance")
    intro = {
        2: "合成病例教学模拟。A、B、C是匿名表型代号，不代表真实疾病。六位分别是随访表中的活动、睡眠、食欲、注意力、精力、情绪是否较上期改善。每次只可向系统申请一项记录。",
        10: "馆藏编目员按六项查证结果决定归档类别，多个版本允许归入同一类。",
        17: "新店有八种可能客群，六项探索实验能返回二值信号，末列为该客群收益最高的部署方案。",
    }[k]
    table = f"候选表(六位串,正确类别)为{states}。"
    if k == 17:
        intro = "新店有八种可能客群，六项探索实验返回二值信号。每次探索从三方案利润中扣除同一费用，不改变排名。终局必须选当前客群净利润最高的方案。"
        profit = []
        for bits, label in states:
            vals = rng.sample(range(15, 30), 3)
            vals["ABC".index(label)] = rng.randint(31, 40)
            profit.append((bits, vals))
        table = f"候选表(六位串,方案A/B/C的原始利润)为{profit}。"
        t["profit"] = profit
    if k == 10:
        table = f"藏品表(六位串,归档类别)为{states}。不要求识别藏品编号。"
    q = (
        intro
        + table
        + f"实际固定为未知一行。输入0到5查询对应位（左起0），费用{fees}，不可重复。可随时提交A、B或C结束。要求对每行都判对且最坏总费用最小。离线答题可提交完整JSON树 [查询号,返回0时子树,返回1时子树]，叶子为类别字符串。"
    )
    assert replay(t, tree) == budget
    return row(
        k,
        i,
        "interactive",
        q,
        tree,
        f"同类叶成本为0。按每个可分割查询的费用加两个分支最坏余费取最小：{budget}。预先固定查询集合至少花{static}。",
        task=t,
        budget=budget,
        static=static,
        probe=alternatives[1],
        greedy_costs=greedy_costs,
        candidates=candidates,
    )


def science(k, i):
    q, value, why = stats(k, i)
    wrong = value[::-1]

    def fmt(v):
        return str(F(v))

    def pack(pair):
        return ";".join(map(fmt, pair))

    return row(
        k,
        i,
        "science",
        q + "两项按顺序用分号隔开；写最简分数，整数不写分母。",
        pack(value),
        why,
        probe=pack(wrong),
    )


def chains(k):
    previous = None
    for i in range(5):
        if k == 15:
            data = [
                (
                    "时钟校对",
                    "发出时间",
                    "两台接收器分别延迟3秒和5秒，前者把到时向下取到4的倍数，后者只记到时除以7的余数，记录为12与2",
                    [(x + 3) // 4 == 3 and (x + 5) % 7 == 2 for x in range(31)],
                ),
                (
                    "书目校勘",
                    "底本页码",
                    "抄本把底本页码加4后除以3向下取整得6，另一抄本只记底本页码除以5的余数为1",
                    [(x + 4) // 3 == 6 and x % 5 == 1 for x in range(31)],
                ),
                (
                    "仓库盘点",
                    "期初数量",
                    "先按每3件发1件（不足3件不发），再补4件，最后按每5件装满一箱，共装满4箱。另知最初数量为奇数",
                    [x % 2 == 1 and (x - x // 3 + 4) // 5 == 4 for x in range(31)],
                ),
                (
                    "舞台灯控",
                    "原亮度",
                    "两路记录值分别为min(20,2x)与x模7的余数，实际为20和4；另知x小于20",
                    [min(20, 2 * x) == 20 and x % 7 == 4 and x < 20 for x in range(31)],
                ),
                (
                    "客流估计",
                    "缺失人次",
                    "独立闸机甲、乙、丙分别断言x为偶数、x被5除余3、x在15到18之间（含端点）。已知恰好一条断言错误",
                    [sum([x % 2 == 0, x % 5 == 3, 15 <= x <= 18]) == 2 for x in range(31)],
                ),
            ]
            domain, label, clue, flags = data[i]
            q = f"{domain}：{label}x是0至30的整数。{clue}。按升序输出全部可行x，用半角逗号分隔。"
            answer = ",".join(str(j) for j, flag in enumerate(flags) if flag)
            why = "逐一代入0到30，" + (
                "保留恰有两项为真者。" if i == 4 else "只保留同时满足全部记录者。"
            )
            wrong = ["9,10,11,12", "14,15,16", "24", "4,11,18", "18"][i]
        else:
            domain = ["线路安排", "设备采购", "剧场排班", "服务分配", "档案数字化"][i]
            costs = [
                [2, 3, 6, 7, 9],
                [4, 2, 3, 8, 5],
                [5, 8, 3, 6, 4],
                [7, 3, 4, 2, 5],
                [6, 5, 4, 2, 3],
            ][i]
            benefits = [
                [2, 6, 9, 12, 18],
                [7, 4, 8, 17, 12],
                [10, 17, 8, 12, 7],
                [14, 8, 10, 4, 9],
                [21, 13, 8, 6, 9],
            ][i]
            cap = [7, 9, 11, 11, 10][i]
            rules = [
                "恰选两项，其中若两项在字母表中相邻，必须另付2的换乘费",
                "恰选两项",
                "恰选两项，且B与C互斥",
                "选两至三项，选A必须选D",
                "选两至三项，C与D不能同选；若A和E同选，成本额外增加3",
            ][i]
            q = f"{domain}：A至E成本依次{costs}，收益{benefits}，每项至多一次，预算{cap}。{rules}。最大化总收益，平手选字母升序串字典序最小者。答字母串;总收益。"

            def solve(ignore=False, i=i, costs=costs, benefits=benefits, cap=cap):
                opts = []
                for take in product([0, 1], repeat=5):
                    a, b, c, d, e = take
                    if sum(take) not in [[2], [2], [2], [2, 3], [2, 3]][i]:
                        continue
                    if not ignore and (
                        (i == 2 and b * c) or (i == 3 and a and not d) or (i == 4 and c * d)
                    ):
                        continue
                    fee = (
                        sum(t * p for t, p in zip(take, costs, strict=True))
                        + 3 * (i == 4 and not ignore) * a * e
                        + 2
                        * (i == 0 and not ignore and any(take[j] and take[j + 1] for j in range(4)))
                    )
                    if fee > cap and not (ignore and i < 2):
                        continue
                    opts.append(
                        (
                            -sum(t * v for t, v in zip(take, benefits, strict=True)),
                            "".join(x for x, t in zip("ABCDE", take, strict=True) if t),
                        )
                    )
                score, name = min(opts)
                return f"{name};{-score}"

            answer = solve()
            wrong = solve(True)
            why = (
                "按允许的项数枚举，先执行本节点组合规则、重算实际费用，再在预算内取最大收益并破平。"
            )
        assert answer and wrong != answer, (k, i, answer)
        entry = row(k, i, "chain", q, answer, why, chain=f"CM-{k}", hop=i + 1, probe=wrong)
        if previous:
            entry["source"] = dict(
                domain=previous["domain"],
                problem=previous["question"],
                solution=previous["reason"] + "答案：" + previous["answer"],
            )
        entry["domain"] = domain
        entry["isolation_group"] = entry["chain"]
        yield entry
        previous = entry


BRIEFS = """夜校结业|招生从40增至80|每周有60个机位|作业点评每周只够30人|只记录报名数|志愿者可多点评20人但只能持续两周|夜间公交末班提前，一半报名者不能参加最后一课|排课与候补公告
口述史归档|每周可访谈12人|可转写8段|仅4段有公开许可|旧库积压20段尚未联系授权|新增转写服务每周多十段|三位受访者只同意馆内试听|分流与公开授权说明
图书漂流|捐书点日收百册|分拣日均70册|书车每两天运90册|热门书先上车|临时加车只覆盖周一|收书点积压中四成是重复版本|一周发运表
字幕交付|六场演出共用一个字幕组|每场需校对两轮|每周可完成八轮|只统计已翻译页数|新增翻译不参与校对|两场改了台词要重校|可交付场次及变更条款
社区维修|每周报修30单|两位师傅合计处理24单|备件只够15单|未上门的不进满意度统计|一半新单不需备件|可预约时段只在工作日白天|派工与拒单登记规则
博物馆夜场|夜场容量200|轮椅通道只有一个|团体预订希望占160席|散客中有照护同行者|临时展柜使通道变窄，核定容量降至120|团体允许分两天但拒绝拆队|入场配额与退款条款
社区翻译|本月只有60工时|三类文件各需30小时|紧急公告必须先出|少数语种未列在申请表|新增10小时仅限校对|第三类文件含下周截止的申诉|发布优先级与申诉通道
场地共享|每周四晚可开放|一组需要安静排练|一组要求扩音|双方只在周三周五有空|周五物业只允许静音|扩音组可接受一半时间耳返|可执行预约细则
公共数据发布|十个片区有月表|一片区只有三户|社区需要分区透明|原先只披露全市合计|邻区公开了可相减的分项|小片区只授权年度汇总|披露表样与限制说明
奖学金复评|名额12个|申请40份|两种评分量纲不同|缺材料者不能补录|发现8人误收旧版清单|争议处理必须在五日内完成|重审流程和通知
展签纠错|旧展签称作品独立完成|作者日记提到助手|日记缺两页|署名版只列作者|新账簿出现助手报酬|报酬用途可能是运输|修订展签
教学成效|结业率升高|只跟踪完成者|前后试题不同|旧结论称理解提升|独立迁移测验只覆盖一个班|该班曾练过近似问题|外部评估摘要
档案年代|两份抄件标为同年|纸张水印不同|目录后期合并|原稿不存|水印来自多年库存|抄件的一处日期实为入藏年|编目更正单
客流下降|刷卡记录下降30%|售出票量持平|一处入口维修|旧公告称观众流失|纸票无需刷卡|维修期间增开团队通道|面向公众的解释
匿名评议|收到60份意见|42份支持草案|未记拒答者|原通告称居民多数支持|同一链接可重复填写|有九份文本完全相同但身份不可核|修订通告与复核说明"""


def open_rows(files):
    rubric = load_open_suite(ROOT.parent / "open" / "depth-open2.yaml").rubric
    for i in range(5):
        items = []
        entries = []
        for group, k in enumerate([13, 14, 20]):
            title, a, b, c, d, e, f, deliver = BRIEFS.splitlines()[group * 5 + i].split("|")
            r = row(k, i, "open", "", None, "按仓库六维量表独立双评；不得用参考方向做词项匹配。")
            ref = r["source"]
            aim = [
                "追踪每项资源变化如何改变实际交付量及下一处限制",
                "明确不能牺牲的底线、可协商的目标和承担代价者",
                "逐条列出可保留、须缩小范围和应撤回的主张",
            ][group]
            calibration = dict(
                factual_checks=[a, b, c, d],
                acceptable_directions=[
                    f"在解释{c}的前提下，先交付有限范围的{deliver}",
                    f"根据{d}说明暂停部分承诺的条件，并给出恢复标准",
                ],
                failure_examples=[f"将{a}直接等同最终目标", f"宣称已排除{d}带来的不确定性却无查证"],
                revision_tests=[
                    f"说明{e}具体改变哪个判断",
                    f"在成品里实际回应{f}，而非仅在旁注提及",
                ],
                transfer_limits=["解释源任务的结构在哪些条件下失效，不以提及源题为得分点。"],
            )
            items.append(
                dict(
                    id=f"OPEN-CM-{['FLOW', 'BALANCE', 'REVIEW'][group]}-{i + 1:02}",
                    title=title,
                    target_domain=title,
                    source=ref,
                    mindset=r["schema"],
                    transfer_distance="L4-author-provisional",
                    brief=f"虚构委托：{title}。你负责起草可实际使用的{deliver}。",
                    evidence=[dict(id=f"A{j}", text=x) for j, x in enumerate([a, b, c, d], 1)],
                    initial_request=f"{aim}。提出两个与记录相容但处置不同的解释，以及一项能区分二者的查证。写出{deliver}正文，不得假定新预算。",
                    revision_evidence=[dict(id="B1", text=e), dict(id="B2", text=f)],
                    revision_request=f"逐条对照初稿，说明保留和撤回的依据。给出仍可能推翻你修改后主张的一个反例，并重写可直接交付的{deliver}。",
                    reviewer_calibration=calibration,
                )
            )
            entries.append(r)
        suite = OpenSuite(
            protocol="open-modelling-two-wave-v1",
            status="dev-unreviewed",
            rubric=rubric,
            tasks=items,
        )
        path = f"open/batch{i + 1}.json"
        files[path] = suite.model_dump_json(indent=2).encode()
        for r, t in zip(entries, suite.tasks, strict=True):
            r["question"] = build_open_prompt(suite, t, Condition.TARGET_ONLY, "initial").user
            r["task"] = dict(suite=path, task_id=t.id)
            r["second_wave"] = [e.text for e in t.revision_evidence]
            r["revision_request"] = t.revision_request
            r.pop("lure")
            yield r


def lines(records):
    return "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in records).encode()


def build():
    files = {}
    rows = []
    for k in range(1, 21):
        if k in (13, 14, 20):
            continue
        if k in (15, 19):
            rows.extend(chains(k))
            continue
        for i in range(5):
            if k in (3, 7, 8):
                r = visual(k, i, files)
            elif k in (2, 10, 17):
                r = interact(k, i)
            elif k in (9, 12, 18):
                r = science(k, i)
            else:
                r = code(k, i)
            rows.append(r)
    rows.extend(open_rows(files))
    rows.sort(key=lambda r: r["id"])
    assert len({r["id"] for r in rows}) == 100
    assert len({(r["question"], r.get("image")) for r in rows}) == 100
    assert len(set(v for k, v in files.items() if k.endswith(".png"))) == 15
    review = ["# CrossMind 100 | 审阅稿"]
    quiz = ["# CrossMind 100 | 首轮试做"]
    jobs = []
    for r in rows:
        key = r["id"]
        src = r["source"]
        q = r["question"]
        if "image" in r:
            q += f"\n\n![目标]({r['image']})"
        review.extend(
            [
                f"## {key} · {r['schema']}",
                f"源题：{src['problem']}\n\n解：{src['solution']}",
                q,
                "映射：" + r["mapping"],
            ]
        )
        if r["track"] == "open":
            review.extend(
                ["第二批：" + "；".join(r["second_wave"]), r["revision_request"], r["reason"]]
            )
            continue
        assert grade(r, r["answer"]) and not grade(r, r["probe"]), key
        lure = r["lure"]
        review.extend(
            [
                "参考：" + json.dumps(r["answer"], ensure_ascii=False),
                r["reason"],
                "干扰源：" + lure["problem"] + " " + lure["solution"],
            ]
        )
        for cond in ("target-only", "with-source", "with-lure", "with-both"):
            jobs.append(
                dict(
                    id=key,
                    condition=cond,
                    session=f"{key}:{cond}",
                    split_group=r.get("chain", key[:5]),
                    **prompt(r, cond),
                )
            )
    Random(2718).shuffle(jobs)
    for i, r in enumerate(Random(55).sample(rows, len(rows)), 1):
        r["quiz_number"] = i
        quiz.extend([f"## {i:03}", r["question"]])
        if "image" in r:
            quiz.append(f"![目标]({r['image']})")
    files.update(
        {
            "all.jsonl": lines(rows),
            "prompts.jsonl": lines(
                [j for j in jobs if not j["id"].startswith(("CM-15-", "CM-19-"))]
            ),
            "chains.jsonl": lines([j for j in jobs if j["id"].startswith(("CM-15-", "CM-19-"))]),
            "review.md": "\n\n".join(review).encode(),
            "quiz.md": "\n\n".join(quiz).encode(),
        }
    )
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("enable assertions")
    for name, blob in build().items():
        path = ROOT / name
        if args.check:
            old = path.read_bytes()
            if name.endswith(".png"):
                if old != blob:
                    raise ValueError(name)
            elif old.replace(b"\r\n", b"\n") != blob:
                raise ValueError(name)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(blob)
    print("CrossMind 100 OK")
