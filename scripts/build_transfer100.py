"""Deterministic rejection sampling. Keep prototypes separate from current-research."""

import argparse
import json
from collections import Counter
from itertools import combinations, product
from random import Random

from mindsetbench.data.validate import validate_difficulty_design
from mindsetbench.models.case import Case
from mindsetbench.verification.transfer_worlds import IDS, ROOT, costs, plans, witness


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def generate(k, r, mode):
    def row(n, a, b):
        return [r.randint(a, b) for _ in range(n)]

    if k == "G":
        # Possible triples are constrained by a partial census, not independent draws.
        states = r.sample(list(product(range(1, 9), repeat=3)), 10 + mode)
        weights = [[1, 2, 3], [3, 1, 2], [2, 4, 1], [4, 2, 3]][mode]
        tests = r.sample([(a, b, t) for a, b in combinations(range(3), 2) for t in [7, 9, 11]], 6)
        signals = [
            [
                int(
                    (s[a] + s[b], 2 * s[a] + s[b], s[a] + 2 * s[b], abs(s[a] - s[b]) + 6)[mode] >= t
                )
                for a, b, t in tests
            ]
            for s in states
        ]
        values = [sum(u * v for u, v in zip(s, weights, strict=False)) for s in states]
        return dict(
            kind=k,
            states=states,
            weights=weights,
            tests=tests,
            signals=signals,
            values=values,
            fees=row(6, 1, 5),
        )
    if k == "D":
        return dict(
            kind=k,
            signals=[row(5, 0, 1) for _ in range(6 + mode)],
            fees=row(5, 1, 5),
            surcharge=mode,
            damage=[row(4, 0, 10) for _ in range(5)],
            loss=[row(4, 0, 20) for _ in range(6 + mode)],
        )
    if k == "B":
        ops = [
            (c, r.randint(1, 8 if c == "R" else 510))
            for c in ["XXSCCR", "XXSSCR", "XXXCSR", "XXCSRR"][mode]
        ]
        r.shuffle(ops)
        return dict(
            kind=k,
            initial=r.sample(range(512), 4),
            goal=r.randrange(1, 511),
            ops=ops,
            fees=row(6, 1, 6),
            stuck=[0, 256, 16, 1][mode],
        )
    if k == "H":
        order = r.sample(range(6), 6)
        return dict(
            kind=k,
            edges=r.sample(list(combinations(order, 2)), 2 + mode),
            types=row(6, 0, 2),
            switch=r.randint(2, 5),
            release=row(6, 0, 4 * mode),
            times=[row(6, 1, 7) for _ in range(4)],
            due=row(6, 7, 29),
            weights=row(6, 1, 5),
        )
    w = dict(
        kind=k,
        returns=[
            [
                sorted(row(5, 0, 14), reverse=mode % 2 == 0) if mode < 2 else row(5, 0, 14)
                for _ in range(4)
            ]
            for _ in range(4 + mode)
        ],
    )
    w["caps"] = [
        max(sum(sum(a[:n]) for a, n in zip(s, p, strict=False)) for p in plans(w))
        for s in w["returns"]
    ]
    return w


def simpler(w):
    k = w["kind"]
    if k == "G":
        return w
    if k == "D":
        return dict(w, damage=[[0] * 4] * 5)
    if k == "B":
        return dict(w, initial=w["initial"][:1])
    if k == "H":
        return dict(w, switch=0)
    return dict(w, caps=[100] * len(w["returns"]))


def select(k, r, mode, seen):
    rejected = Counter()
    for _ in range(500):
        w = generate(k, r, mode)
        w["mode"] = mode
        foil = simpler(w)
        values = {p: costs(w, p) for p in plans(w)}
        easy = {p: costs(foil, p) for p in values if k != "G" or p[1] == p[2]}

        def key(v):
            return max(v), sum(v)

        best = min(values, key=lambda p: key(values[p]))
        copied = min(easy, key=lambda p: key(easy[p]))
        if any(
            max(values[p]) <= max(values[best])
            for p, v in easy.items()
            if key(v) == key(easy[copied])
        ):
            rejected["shortcut-not-strictly-worse"] += 1
            continue
        if k == "B" and (
            len(best) < 3 or max(values[best]) < 10 or all(w["ops"][j][0] == "X" for j in best)
        ):
            rejected["short-or-degenerate-program"] += 1
            continue
        if k in "GD" and any(
            (p[1] == p[2] or len({s[p[0]] for s in w["signals"]}) < 2)
            and key(v) == key(values[best])
            for p, v in values.items()
        ):
            rejected["branch-unused"] += 1
            continue
        if k == "G" and (len({(s[best[0]], s[best[1 + s[best[0]]]]) for s in w["signals"]}) < 4):
            rejected["redundant-second-query"] += 1
            continue
        if len(values) < 30 or (k, best) in seen:
            rejected["small-or-repeated"] += 1
            continue
        seen.add((k, best))
        a = witness(best, values[best])
        b = witness(copied, easy[copied])
        stats = dict(
            options=len(values),
            tied=sum(key(x) == key(values[best]) for x in values.values()),
            losses=values[best],
            shortcut_losses=values[copied],
            foil_losses=easy[copied],
            rejected=dict(rejected),
        )
        return w, a, b, stats
    raise RuntimeError((k, mode, rejected))


DOMAINS = {
    "G": ["社区就业回访", "图书馆借阅调查", "展览无障碍服务", "博物馆会员续订"],
    "D": ["古籍纸张修复", "留声机母盘抢救", "壁画加固", "戏服褪色修复"],
    "B": ["灯阵校准", "电子墨水铭牌", "投影遮片", "织机纹样"],
    "H": ["巡演装台", "录音棚混录", "馆藏数字化", "文物修复排期"],
    "J": ["夜校名额", "志愿者派驻", "社区翻译时段", "应急借阅点补书"],
}


def statement(w, domain, foil=False):
    k = w["kind"]
    p = f"{domain}。所有下标、情景号从0起，矩阵按行列编号。"
    if k == "G":
        formula = ["a+b", "2a+b", "a+2b", "|a−b|+6"][w["mode"]]
        p += f"三组的有效响应人数只可能是以下三元组之一，每行一个真实情景：{w['states']}。指标是三组人数分别乘{w['weights']}后求和。出于隐私只能收到二值报告，不能看个人记录。六种核查(组号a,组号b,t)在两组人数代入{formula}后至少为t时报1，否则报0：{w['tests']}。各次费用{w['fees']}。"
        p += "必须核查两次，不能重复同一项。plan=[首查,首报0时再查,首报1时再查]。"
        p += "两次核查须事先锁定，后两项必须相同。" if foil else "第二次可根据首报选择。"
        p += "每个情景损失为两次实际费用加上与该路径两次报告均相容的所有行中指标最大值减最小值。"
    if k == "D":
        p += f"每行是一种可能材料。五种检测的报告见行内五列{w['signals']}，检测费{w['fees']}；各材料采用四种工艺的基础损失依次为{w['loss']}。"
        p += (
            "检测不影响后续工艺。"
            if foil
            else f"取样会留下不可逆损伤，按检测行、工艺列额外计损{w['damage']}，不是按材料行。"
        )
        p += "只能做一次检测，只看见该项的0或1，不能看见材料行号。plan=[检测号,报0选用的工艺,报1选用的工艺]。情景损失为检测费、工艺基础损失和损伤之和。"
        if w["surcharge"]:
            p += f"若两个分支选不同工艺，须预备两套工具，在每个情景中另加{w['surcharge']}。"
    if k == "B":

        def grid(x):
            s = f"{x:09b}"
            return "/".join(s[i : i + 3] for i in (0, 3, 6))

        ops = [c + str(m) if c == "R" else c + grid(m) for c, m in w["ops"]]
        states = w["initial"][:1] if foil else w["initial"]
        if w["stuck"]:
            p += f"故障掩码{grid(w['stuck'])}为1的格子在每条指令执行后立即被清零，初图不预清零。"
        p += f"3×3二值图按行读成九位，斜线仅分行。可能初图依次{[grid(x) for x in states]}，目标{grid(w['goal'])}。六条指令{ops}，费用{w['fees']}。X/S/C分别将掩码1处反转/置1/清0，R后数字为九位整串循环左移位数。plan是1至4条不同指令编号组成的有序数组。无读回，同一程序作用于每种初图。情景损失为终图错格数乘10加指令总费。"
    if k == "H":
        p += f"六项任务各做一次，从时刻0起按plan给出的任务编号排列串行执行。每对先后关系(前,后)必须满足：{w['edges']}。各情景工时按任务号为{w['times']}，截止时刻{w['due']}，延期单价{w['weights']}。设备类型{w['types']}，首项免准备，相邻类型不同时先准备{0 if foil else w['switch']}小时。准备后若未到货则等到该项到货，随即开工。到货时刻{w['release']}。情景损失是每项完成时刻超过截止的正差乘该项单价再求和。"
    if k == "J":
        p += f"四个站点共分8份，每站0到5份整数，plan按站点顺序给数量。各情景下四站的逐份新增服务量为{w['returns']}，分n份必须累加前n个数，不能跳选。"
        p += (
            "情景损失为固定目标100减实际总服务量。"
            if foil
            else "情景损失为若事先知道该情景、按同样限制最优分配可得的总服务量减实际总服务量。"
        )
    return (
        p
        + "提交同一方案覆盖全部情景。先最小化最大损失，再最小化全部情景损失之和（逐行计，不去重）。并列均可。"
    )


FORMAT = "仅含四键的JSON对象：plan为题定整数数组，worst为该方案最大损失，total为该方案全部损失之和，scenario为任选一个达到最大损失的情景号。均用整数。"

# Independent worked microtasks. Only the transferable operation is shared.
CARDS = {
    "G": (
        "分组可识别性",
        "P8",
        "程序诊断",
        "四个运行状态的首个日志位分别为0、0、1、1。错误严重度分别为1、9、3、12。还可读取一个调试位，X在四状态依次为0100，Y为0001。后一次读取可依赖首位。如何使仍有可能的严重度跨度最小？",
        "首位把状态分为两对。0支中X能区分而Y恒为0；1支中Y能区分而X恒为0。每支只需区分仍相容的状态。这样每个叶子只剩一个可能严重度，跨度为0，不可能更低。若事先固定X则1支跨度9，固定Y则0支跨度8。",
        "0读X，1读Y，最坏跨度0",
        "状态/人数组合 日志位/核查报告 严重度/加权指标 剩余跨度/区间宽度",
        "首报划分可行集|二查只依赖首报|同路径不可区分|目标取叶中极差",
        "首查不再指定，且每条路径有不同费用",
        "先按报告分支，再比较每条路径的宽度加费用",
        "事前固定两次查询",
    ),
    "D": (
        "检测改变后续收益",
        "P8",
        "软件维护",
        "两种故障各需专用补丁，选错损失9。直接选补丁不花钱。一次日志探测能区分故障，花2，但探测留下临时文件，之后装补丁甲需另付4，装乙无额外花费。先探测是否值得？按最大损失最小化。",
        "不测固定装一款必有一种故障损失9。测后在甲故障分支比较4与9，在乙分支比较13与0；分别选甲乙。两分支含探测费的损失为6和2，最坏为6。错误地只算信息价值会估成2。",
        "探测后按故障装相应补丁，最坏6",
        "故障/材料 日志/检测 补丁/工艺 临时文件/损伤",
        "观测先于处置|检测本身收费|处置成本随观测操作改变|按最坏分支比较",
        "一个报告可能对应多种材料，不能逐材料选工艺",
        "同报共享工艺，计入检测和处置的联合损失",
        "忽略取样引起的损伤",
    ),
    "B": (
        "共同程序与覆盖顺序",
        "P5",
        "仓库配置",
        "仓库有两个货位，每位状态为满1或空0，起始只可能00或10。A补满第一位，B同时反转两位，动作各可用一次。无法查看起始库存，希望同一串操作都达到01，能否做到？",
        "没有A时两种初态始终不同。A将两种初态都映到10，随后B变成01。若先B后A，两种初态最后都是11。关键是前缀先消除初态差异，再把共同结果送到目标。",
        "AB",
        "货位/像素 库存/初图 补满/置位 反转/异或",
        "一串操作跨初态共用|操作不可复用|覆盖可抹掉历史差异|交换顺序可能改变结果",
        "精确复现可能不可达，操作另有代价",
        "逐指令推进全部初图，再比较最大残差与代价",
        "只对第一张初图求最优",
    ),
    "H": (
        "次序相关切换成本",
        "P1",
        "编译系统",
        "三个构建任务A、B、C的工时分别为2、2、1，截止时刻为3、5、6。A早于C，A与C使用同一工具，B用另一工具。不同工具间切换用时2。首项免准备。求总延期最小的串行次序。",
        "ABC完成于2、6、9，总延期4；ACB完成于2、3、7，总延期2；BAC完成于2、6、7，总延期4。合法序列只有这三条。合并同类任务节省的准备时间会影响其后全部截止期。",
        "ACB，总延期2",
        "构建/工序 依赖/前置条件 工具/设备 超时/延期",
        "前置关系限制顺序|换型消耗时间|完成时刻沿顺序累积|只累计正超期",
        "工时跨情景改变，截止损失有不同权重",
        "每个情景重放同一顺序，先准备再等到货",
        "忽略换型时间",
    ),
    "J": (
        "按情景比较机会损失",
        "P1",
        "赛事战术",
        "雨天与晴天的三套战术得分分别为A(9,2)、B(6,4)、C(1,5)。赛前选定一套，想让事后与该天气下的最佳得分差距在最坏情形下也尽量小。",
        "天气不同，比较基准分别为9与5。A的差距为0和3，B为3和1，C为8和0。A和B最大差距均为3，若以差距和破平则A胜。直接最大化最低得分则误选B。",
        "A，最大差距3，合计3",
        "天气/服务情景 战术/分配 得分/服务量 最佳战术/情景最优分配",
        "行动先于情景揭示|所有情景共用同一行动|每列基准不同|损失是与本列最优差距",
        "战术集合未列出，须按配额和前缀生成",
        "先枚举合法分配恢复每个情景自己的基准，再比较差额",
        "固定一个共同目标值",
    ),
}


def record(id_, k, w, a, b, stats):
    title, paradigm, domain, src, sol, ans, objects, relations, added, repair, trap = CARDS[k]
    topic = DOMAINS[k][w["mode"]]
    problem = statement(w, topic)
    w["problem"] = problem
    entry = "mindsetbench.verification.transfer_cases:verify"
    hint = dict(insight=repair, when_to_use=added)
    negative = dict(insight=trap, when_to_use="面对多个可能情景时")

    def spec(x):
        return dict(parts=[dict(type="string", value=dump(x))])

    lure_sol = f"{trap}。只在这个简化约定下，遍历全部合法方案，对每个方案逐行重放，按最大损失、损失和两级比较。最优例{b['plan']}各行损失为{stats['foil_losses']}。"
    return Case.model_validate(
        dict(
            id=id_,
            version="1.0",
            split="dev",
            level=3,
            thread=k + "-" + title,
            paradigm=paradigm,
            schema_id="transfer100-" + k,
            schema_name=title,
            source=dict(domain=domain, problem=src, solution=sol, answer=ans),
            target=dict(
                domain=topic,
                problem=problem,
                answer=spec(a),
                answer_format=FORMAT,
                evaluation=dict(kind="transfer-plan", variant="frontier"),
            ),
            mapping=dict(
                objects=dict(o.split("/") for o in objects.split()),
                shared_relations=relations.split("|"),
                varied=["Surface", "Domain", "Model", "Method"],
                added_relations=[added],
                adaptation_required=[repair],
            ),
            lure=dict(
                problem=statement(w, topic, True),
                solution=lure_sol,
                answer=spec(b),
                why_surface_similar="沿用同一业务情境及大部分观测参数",
                why_structurally_different=trap,
            ),
            copy_probe=dict(answer=spec(b), derivation=lure_sol),
            hints=dict(schema_name=title, oracle_mindset=hint, false_mindset=negative),
            verification=dict(entrypoint=entry, method="exhaustive-replay"),
            provenance="original-transfer100",
            method="schema-first",
            difficulty=dict(
                family="transfer100-" + k,
                intended_band="D3",
                drivers=["search", "robust-optimization"],
                source_role=title,
                success_criterion="合法且全情景成本、见证和两级最优性均通过",
                depth_steps=[
                    relations.split("|")[0],
                    added,
                    repair,
                    "构造最坏情景见证并核对总损失",
                ],
            ),
        )
    )


def trace(w, a):
    p = a["plan"]
    j = a["scenario"]
    k = w["kind"]
    if k == "G":
        branches = {}
        for idx, row in enumerate(w["signals"]):
            b = row[p[0]]
            sig = str(b) + str(row[p[1 + b]])
            branches.setdefault(sig, []).append(idx)
        result = []
        for sig, ids in sorted(branches.items()):
            v = [w["values"][i] for i in ids]
            fee = w["fees"][p[0]] + w["fees"][p[1 + int(sig[0])]]
            result.append(f"报告{sig}相容行{ids}，区间[{min(v)},{max(v)}]，费用{fee}")
        return "；".join(result)
    if k == "D":
        report = w["signals"][j][p[0]]
        act = p[report + 1]
        terms = [
            w["fees"][p[0]],
            w["loss"][j][act],
            w["damage"][p[0]][act],
            w["surcharge"] * (p[1] != p[2]),
        ]
        return f"最坏行{j}报告{report}，选工艺{act}。检测、基础损失、损伤、备料分别为{terms}。"
    if k == "B":
        x = w["initial"][j]
        steps = [f"{x:09b}"]
        for op in p:
            c, m = w["ops"][op]
            if c == "R":
                x = (x << m | x >> (9 - m)) & 511
            else:
                x = {"X": x ^ m, "S": x | m, "C": x & ~m}[c]
            x &= ~w["stuck"]
            steps.append(f"{x:09b}")
        return f"最坏初图{j}的回放：{' → '.join(steps)}，错{(x ^ w['goal']).bit_count()}格，指令费{sum(w['fees'][op] for op in p)}。"
    if k == "H":
        clock = 0
        done = []
        penalty = []
        for i, x in enumerate(p):
            if i and w["types"][x] != w["types"][p[i - 1]]:
                clock += w["switch"]
            clock = max(w["release"][x], clock) + w["times"][j][x]
            done.append(clock)
            penalty.append(max(0, clock - w["due"][x]) * w["weights"][x])
        return f"最坏行{j}按排期顺序完成时刻{done}，逐项延期损失{penalty}。"
    got = [sum(sum(a[:n]) for a, n in zip(row, p, strict=True)) for row in w["returns"]]
    return f"各情景分别重排可得{w['caps']}；固定配额下得到{got}，逐项作差。"


def build():
    rng = Random(521)
    seen = set()
    rows = []
    worlds = {}
    stats = {}
    quiz = ["# Transfer100 试做", "每题单独作答。" + FORMAT]
    review = ["# Transfer100 研究稿", "开发候选，非校准结果。" + FORMAT]
    for case_id in IDS:
        _, k, j = case_id.split("-")
        w, a, b, st = select(k, rng, (int(j) - 1) // 5, seen)
        c = record(case_id, k, w, a, b, st)
        rows.append(c)
        worlds[case_id] = w
        stats[case_id] = st
        if j == "01":
            review.extend(["## " + c.thread, c.source.problem, c.source.solution])
        parts = ["### " + case_id, c.target.problem]
        quiz.extend(parts)
        review.extend(
            [
                *parts,
                f"核验：{st['options']}个合法方案，{st['tied']}个并列最优。示例各行损失{st['losses']}。",
                dump(a),
                trace(w, a),
                "适配：" + c.mapping.adaptation_required[0],
                "诱饵：" + c.lure.problem,
                c.lure.solution,
                dump(b),
                f"在真实规则下照搬其方案：{st['shortcut_losses']}。",
            ]
        )
    report = validate_difficulty_design(rows, require_metadata=True)
    if report.issues:
        raise ValueError(report.issues[:3])
    return {
        "cases.jsonl": "\n".join(c.model_dump_json(exclude_none=True) for c in rows),
        "worlds.json": dump(worlds),
        "checks.json": dump(stats),
        "quiz.md": "\n\n".join(quiz),
        "review.md": "\n\n".join(review),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    files = build()
    if not args.check:
        ROOT.mkdir(exist_ok=True)
    for name, text in files.items():
        path = ROOT / name
        if args.check:
            if path.read_text(encoding="utf8") != text + "\n":
                raise ValueError(name)
        else:
            path.write_text(text + "\n", encoding="utf8", newline="\n")
    print("Transfer100 OK:", len(IDS))
# Long Chinese problem statements remain intact for review against the rendered corpus.
# ruff: noqa: E501
