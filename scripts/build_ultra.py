"""Build a paired development bank. Run with PYTHONPATH=src."""

# ruff: noqa: E501
import argparse
from pathlib import Path

from mindsetbench.data.validate import validate_difficulty_design
from mindsetbench.models.case import Case
from mindsetbench.structure_lab import design, lines
from mindsetbench.verification.ultra import solve

ROOT = Path(__file__).resolve().parents[1] / "data" / "ultra"
CARDS = [
    (
        "E|软件可靠性|历史文献学|来源依赖",
        "编译器把同一份清单分别写到日志、缓存和构建摘要，另一个检查器独立读取源文件。清单生成时漏了一个模块。三份记录都称模块不存在，检查器称存在。若要找到能同时解释三份错误的最早一个故障点，查哪里？|三份记录共同依赖清单，删除这个共享前驱即可阻断该错误向三处传播。检查器走另一条路径。按数据流回溯，先查清单生成，而不是三次独立投票。|清单生成",
        "研究一条旧港口通航记载。史实成立与不成立的先验赔率为1:3。独立踏勘者在两种情形下写下肯定结论的概率分别是4/5、1/5。现在甲乙两份文献均肯定。甲来自踏勘；{rule}求这组记录的联合似然比（成立比不成立）和史实成立的后验概率。|乙据甲转写，以9/10概率保留结论，否则反写，给定甲后不再依赖史实。|乙来自另一位踏勘者，给定史实后与甲独立。|似然比;后验概率",
        "另两份记录只是同一份底稿的无误复制。底稿肯定的似然比为3，先验赔率1:2。两份都肯定，求联合似然比和后验。|两份只代表一次底稿生成，赔率变为3:2。|3;3/5|将所有证词当作一次底稿并代入旧先验",
        "清单:底稿 日志:抄件 检查器:踏勘者 数据流:来源谱系|观测有生成来源/同一前驱可产生多条记录/共同上游会关联下游/能否独立计数取决于路径|确定性故障定位→带噪来源模型；须计算条件似然，不能数祖先代替概率。|同一前驱与独立采集的差别",
        "甲已肯定时转写概率在两个假设下相同，赔率中消去。|应将两个条件似然比相乘，再乘先验赔率。",
    ),
    (
        "D|行为经济学|古籍保护|只区分行动相关状态",
        "三种行情概率为1/4、1/4、1/2。产品甲收益10、10、0，乙恒为6。订货前可获知前两种之一是否发生，或只知是否第一种。哪种消息价值更高？|无信息选乙得6。区分前两种与第三种，期望8；只知第一种是否发生，期望7。前两种虽不同，却要求同一行动，无须再细分。|前两种对第三种",
        "修复师面对A至F六个可能版本。{rule}四项无误检测在版本属于ABC、ADE、AB、BEF时分别报阳性，第五项在ACF时报阳性；费用依次4、2、3、2、2。须预先购买检测组合，使结果一定足以选工艺。求最低费用、达到最低费用的编号串中字典序最早者、最低费用组合总数。|仅A和C用甲工艺，其余用乙。|仅A、B、C用甲工艺，其余用乙。|费用;升序编号串;组合数",
        "另一次修复仅需区分AB和CD，检测1、2、3阳性集合为A、B、AB，分别花1、1、3。最低费用、编号及方案数？|前两项的双阴性恰为CD，其余属于AB；单项1或2都无法保证区分。|2;12;1|把两项单独标识当作充分证据",
        "行情:版本 产品:工艺 消息:检测 行动分组:工艺分区|状态先于报告存在/报告限制候选/同一报告须采取同一行动/不必分清同行动的状态|先验下期望收益→无先验的最小费用分离集；需要覆盖每个异类对。|需区分哪些版本对",
        "用4和5的两位报告，A、C均为01，B、E为10，D为00，F为11。低于4的单项都不充分。|检测1恰区分两组。检查其他费用不超过4的组合，均有跨类碰撞。",
    ),
    (
        "F|会计审计|天文测量|共享偏差不能分别配平",
        "总账与分账中的两笔差额是12和19。两笔都只可能由同一笔被重复过账的固定金额造成，且各重复一次。是否存在这样的解释？|单独看都能补一笔，但同一笔要同时等于12和19，联立矛盾。若是两笔独立差错，才可分别修正。|否",
        "模拟天文台两套量化读出。星像的真实位置x是0到30的整数格。第一路报告 floor((x+u)/4)=3，第二路因倍率不同报告 floor((2x+v)/5)=6。偏置u、v均为−2至2的整数。{rule}求可能x的最小值、最大值和不同取值数。|两路共用同一个数字偏置寄存器，即u=v。|两个偏置可分别取值，不要求相同。|最小;最大;个数",
        "单一仪器报告 floor(x/4)=3，x为整数，仪器精确。求位置范围和个数。|12至15均可，16进入下一桶。|12;15;4|只读第一档且忽略偏置",
        "账目:读出 同一差错:共同偏置 账实差额:量化偏移 可行解释:可能位置|观测各自限制原因/原因须与所有观测一致/共享参数不能分别拟合/独立参数放宽可行集|精确金额矛盾→量化不等式整数投影；多个偏置组合可能对应同一位置。|量化前偏置是否共享",
        "把两路展开成12≤x+u≤15和30≤2x+u≤34，并对同一u取交。|对每个x分别判断两路偏置是否存在，再取两者交集。",
    ),
    (
        "J|网络工程|建筑空间规划|最坏需求决定保障",
        "广播线路有两个冗余路由。断开任一条上游链路时，路由甲剩余带宽为8或2，乙为4或5。只能部署一个，在未知故障下保障带宽最大的是哪个？|逐路找可以击穿承诺的故障，甲只能保证2，乙能保证4。固定部署后不能在故障发生时重选。|乙",
        "临展需要在隔墙安装前划定两类独立席位。每个甲模块花2单位提供4个甲席，每个乙模块花3单位提供5个乙席。预算14，数量非负整数。每天24人，不同类别不可混坐。{rule}最大化每日保证入座人数，平手依次选总造价低、甲模块少者。|甲客可能有10、14、18人，其余均为乙。|甲客可能有5、10、14、18人，其余均为乙。|甲模块数;乙模块数;保证人数",
        "相同模块与预算，允许任意混坐且只追求总席数最多，来客仍为24。求两种模块数及保证人数。|甲单位造价座位更多，七个甲给28席，可容全部来客。|7;0;24|把专用席位视为可互换容量",
        "链路故障:来客构成 路由:模块方案 带宽:入座人数 部署:隔墙安装|先固定方案/状态后揭示/状态改变有效容量/保障由最坏状态确定|有限路由查表→预算内整数布局；不同服务对象占用不可互换。|低占比极端情景是否存在",
        "四甲二乙最坏为20，若要21，甲至少4个、乙至少3个，超支。|三甲二乙在5人及18人两端均有15。超过15需要至少三乙及三甲，预算不足。",
    ),
    (
        "I|计算机编译|节奏设计|可观测锚点限制重命名",
        "编译器允许临时变量任意改名，但调试接口按名称读取变量t。将t与普通变量u交换名称是否仍能保证调试结果？|不能。接口读到的值会交换。先确定外部可见标记，再只合并保持这些标记的变换。|不能",
        "十二拍循环恰有四个重音。相邻两拍不能同时重读，末拍与首拍也相邻。{rule}不允许倒放。问不同录音模式数，以及其中前六拍恰与后六拍相同的模式数。|没有小节标记，可从任意拍切入，旋转相同视为同款。|小节首拍固定在每三拍的第一拍，只有平移三的倍数拍才视为同款。|模式数;半周重复数",
        "六拍循环两处重音，允许相邻，任意旋转等价。问款数及半周重复数。|两重音最短间距可为1、2、3，仅间距3的模式半周重复。|3;1|把十二拍先压成六拍而不检查周期",
        "变量:节拍位置 名称变换:旋转 调试接口:小节首拍 等价程序:等价录音|内部标号可改变/外部标记约束变换/合并必须保持可见结果/标记增加会细分等价类|程序可观察语义→受邻接约束的轨道计数；还要处理短周期。|小节标记限制旋转群",
        "只保留四个重音且环上无相邻的串，取所有旋转中字典序最小者去重。|每串只比较四个小节对齐的旋转。周期六的性质在允许变换下不变。",
    ),
    (
        "G|数据压缩|劳动经济调查|汇总损失的自由度",
        "图像压缩器只保存每对像素的和为10，两个原始值在0至10间。能否唯一恢复左像素比右像素多多少？|不能。(10,0)与(0,10)的码相同，但差为10与−10。相同观测下寻找相反极值，而不是随意均分。|不能",
        "甲乙两个用工片区，已核实名单中有工作者分别28人和19人。另有20人与30人未分类，统一补查只公布其中工作者合计24人。令两区未分类者中的工作人数分别为x和y。{rule}加权指数按甲区所有工作者每人2分、乙区每人1分。求指数最窄可保证区间。|没有其他信息。|补查还确认乙区的y不超过甲区x的两倍。|下界;上界",
        "若补查明确甲乙各12人工作，名单仍有28和19个已核实工作者，按同样权重求区间。|指数为2×40+31=111，已完全确定。|111;111|将未分区的人数均分",
        "左像素:甲区未知人数 右像素:乙区未知人数 编码:补查总数 差值:加权指数|汇总只保留部分信息/同一总数可对应不同分配/重建目标依赖分配/极值须有可行见证|像素非唯一性反例→带容量及比例限制的分层总体部分识别。|额外比例证据是否有效",
        "令y=24−x，指数99+x，x可在0至20之间，两端均可达。|24−x≤2x给x≥8，上界仍是20。",
    ),
    (
        "H|民事程序模拟|舞台调度|例外的作用范围",
        "虚构程序中，申请人只能质疑紧接其发言之前的证词。记录为证词甲、证词乙、申请人。申请人能否直接质疑甲？|甲虽在前，却非直接前项，中间插入乙使该权限失效。不能把局部触发规则拓展为整个历史。|否",
        "剧目A至F各演一场，连续六个时段。A早于D，B早于E，C早于F，D早于F。{rule}求合法节目单数，并提交字典序正中者（偶数取中间偏前者）。|只禁止B演完紧接着演D。|只要B在D之前就禁止该安排，即使中间隔了其他剧目。|数量;六字母串",
        "另三场A、B、D无前置关系，只禁止B紧接D之前。求数量和中间偏前者。|按序有ADB、BAD、DAB、DBA，取第二项。|4;BAD|按三场的局部顺序直接输出",
        "证词:剧目 质疑:演D 插入证词:中间剧目 权限:排期可行性|动作有先后/直接相邻蕴含在前/插入可改变局部效力/全局先后不随插入改变|单次规则解释→偏序线性扩展与序位统计。|限制是局部还是全局",
        "先按四个先后关系过滤六项排列，再删含连续BD的串。|加入D早于B后重新枚举，并取从1计的第6项。",
    ),
    (
        "D|编程调试|电影发行|选择权取决于能否改动作",
        "构建开始前可运行一次探测区分两类缓存故障，但发布脚本已经封存，只能按原定行动运行。探测有成本，无其他用途。应运行吗？|报告即便完全正确也改变不了动作，不能减少错配。除非允许在读到报告后重选脚本，否则不值得付费。|否",
        "发行方可购买一场试映，费用8。市场旺概率2/5，淡概率3/5。旺时好评概率3/4，淡时1/4。扩大发行的净回款旺70、淡−40；不扩大发行为0。{rule}不买则事先择优。求是否买、强制购买后的最优期望净值（扣费）、自由选择时的最优期望净值。|购买后可按好评或差评分支决定是否扩大。|合同要求在试映报告出来前就锁定是否扩大，试映不改变回款。|BUY或SKIP;强制购买值;最优值",
        "另一个项目不买报告可固定得4，花8买报告后可根据消息行动，扣费前最优期望为13。问是否买、强制购买值、最优值。|扣费得5，大于4，应购买。|BUY;5;5|误用另一项目的期望回款",
        "探测:试映 故障:市场状态 脚本:发行决策 封存:合同锁定|信息有成本/报告不直接改变状态/报告须先于行动才有选择价值/锁定使行动不能依赖报告|确定性行动权限→含噪信号下的期望决策树，必须比较可行策略。|报告出现时是否仍能修改行动",
        "不买期望4。好评分支扩大发行贡献21−6=15，差评不扩大；扣费后7。|两分支只能同一行动，强制买后4−8=−4。",
    ),
]


def records():
    for i, card in enumerate(CARDS, 1):
        header, src, question, lure, alignment, notes = card
        code, domain, dest, concept = header.split("|")
        problem, solution, answer = src.split("|")
        base, a, b, fmt = question.split("|")
        lp, ls, la, trap = lure.split("|")
        objects, relations, adapt, condition = alignment.split("|")
        model = adapt.split("→")[1].split("；")[0]
        # Distance is provisional; structural overlap for the two ordering items remains high.
        level = 3 if i in (4, 7) else 4
        for side, rule, explanation in zip("AB", [a, b], notes.split("|"), strict=True):
            gold = solve(i, side == "B")
            steps = [condition, "抽取领域约束", adapt, "复核反事实边界与答案"]

            def spec(value):
                return {"parts": [{"type": "string", "value": part} for part in value.split(";")]}

            yield Case.model_validate(
                dict(
                    id=f"UF-{i:02}-{side}",
                    version="1.0",
                    split="dev",
                    thread=code + "-" + concept,
                    level=level,
                    schema_id=f"UF-{i:02}",
                    schema_name=concept,
                    paradigm="P1",
                    source=dict(domain=domain, problem=problem, solution=solution, answer=answer),
                    target=dict(
                        domain=dest,
                        problem=base.format(rule=rule),
                        answer_format=fmt + "。数值写整数或最简分数。",
                        answer=spec(gold),
                    ),
                    mapping=dict(
                        objects=dict(o.split(":") for o in objects.split()),
                        shared_relations=relations.split("/"),
                        varied=["Surface", "Domain", "Model", "Method"],
                        added_relations=[model],
                        removed_relations=[adapt.split("→")[0]],
                        adaptation_required=[adapt],
                    ),
                    lure=dict(
                        problem=lp,
                        solution=ls,
                        answer=spec(la),
                        why_surface_similar=dest + "相同任务语境和输出",
                        why_structurally_different=trap,
                    ),
                    copy_probe=dict(
                        answer=spec(la), derivation="直接复述诱饵的完整结论；不推断内部错误路径。"
                    ),
                    hints=dict(
                        schema_name=concept,
                        oracle_mindset=dict(insight=adapt, when_to_use=condition),
                    ),
                    verification=dict(
                        entrypoint="mindsetbench.verification.ultra:verify", method="closed-world"
                    ),
                    provenance="original-ultra-dev",
                    derivation=explanation,
                    difficulty=dict(
                        family=f"UF-{i:02}",
                        intended_band="D2",
                        drivers=["structure-recovery", "composition"],
                        source_role=concept,
                        success_criterion="全部字段正确",
                        depth_steps=steps,
                    ),
                )
            )


def build():
    from mindsetbench.models.prompt import Condition
    from mindsetbench.prompting.builders import build_prompt

    cases = list(records())
    report = validate_difficulty_design(cases, require_metadata=True)
    if report.issues:
        raise ValueError(report.issues)
    review = ["# Ultra | 跨域条件对照", "8组，16个目标。每组两题需在不同会话作答，不计作独立家族。"]
    jobs = []
    for c in cases:
        if c.id.endswith("A"):
            review.extend(
                [
                    f"## {c.schema_id} · {c.source.domain} → {c.target.domain} · L{c.level} 暂定",
                    c.source.problem,
                    c.source.solution,
                    "保留：" + "；".join(c.mapping.shared_relations),
                    "重建：" + c.mapping.adaptation_required[0],
                    "诱饵：" + c.lure.problem + c.lure.solution,
                ]
            )
        review.extend(
            [
                f"### {c.id}",
                c.target.problem,
                c.target.answer_format,
                c.derivation + " 答：" + c.target.answer.legacy_value(),
            ]
        )
        for cond in [
            Condition.TARGET_ONLY,
            Condition.WITH_SOURCE,
            Condition.WITH_LURE,
            Condition.WITH_BOTH,
        ]:
            p = build_prompt(c.prompt_view(), cond)
            jobs.append(dict(id=c.id, condition=cond.value, system=p.system, user=p.user))
    lab = design()
    return {
        "cases.jsonl": "\n".join(c.model_dump_json(exclude_none=True) for c in cases),
        "review.md": "\n\n".join(review),
        "prompts.jsonl": lines(jobs),
        "rule_key.jsonl": lines(lab),
        "rule_quiz.jsonl": lines(dict(key=r["key"], prompt=r["prompt"]) for r in lab),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not args.check:
        ROOT.mkdir(exist_ok=True)
    for name, text in build().items():
        path = ROOT / name
        if args.check:
            if path.read_text(encoding="utf8") != text + "\n":
                raise ValueError(name)
        else:
            path.write_text(text + "\n", encoding="utf8", newline="\n")
