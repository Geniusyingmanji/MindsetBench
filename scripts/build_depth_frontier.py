"""Emit the six development cases from audited, shared public world contracts.

Run with --check for a read-only data drift check. Without flags, YAML goes to
stdout. Case gold is a witness used by verifier/tests, not an exact-string rubric.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from mindsetbench.verification.depth_worlds import (
    CONTRACTS,
    PAYOFFS,
    policy_expectations,
    reference_artifact,
)

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data/v1/depth-frontier.yaml"

SOURCES = {
    "cascade-plan": {
        "domain": "串联电源的保护片实验",
        "problem": (
            "五块模块沿一条直线相连。一块烧毁后，它相邻且没有保护片的"
            "模块下一秒也会烧毁，烧毁后不会恢复。第一块受到外部短路必"
            "定烧毁。方案甲给第二块装保护片，方案乙给第四块装保护片。"
            "各会烧毁几块？保护片只能阻断相邻模块传来的故障，挡不住直"
            "接短路。"
        ),
        "solution": (
            "先标出直接短路的一号，再每秒只向未保护的邻居传播。甲停在"
            "一号，坏一块；乙依次烧到二号、三号，停在四号前，坏三块。"
            "保护价值取决于它能截住哪些后续路径；必须将外部直接损坏与"
            "可阻断的跟随损坏分开。"
        ),
        "answer": "甲=1;乙=3",
    },
    "conservation-policy": {
        "domain": "候鸟停留期的觅食勘察",
        "problem": (
            "候鸟还有四天停留。熟悉的湿地每天稳定获得六份食物；新湿地"
            "等可能每天产十二份或零份，勘察一天能完全知道是哪种，但当"
            "天没有食物。之后可以每天自由选择两地。是否先勘察？期望总"
            "食物多少？"
        ),
        "solution": (
            "不勘察得二十四。勘察耗一天，余三天：丰产时选新地，贫瘠时"
            "回熟地，期望三乘以二分之一乘十二加二分之一乘六，等于二十"
            "七。先勘察值得。该方法是在每个可能回复后比较剩余行动收益"
            "，再扣除勘察的机会成本；不要求把与最终选择无关的细节全查"
            "清。"
        ),
        "answer": "勘察;27",
    },
    "causal-witness": {
        "domain": "水库深度仪的共用零点偏差",
        "problem": (
            "同一台仪器在两个位置读出十米与十二米，读数等于真实深度加"
            "共同偏差。只知偏差在负一到正一米之间。第一个位置是否一定"
            "恰好十米深？再考虑两个备选施工动作：真实深度为 d 时，"
            "动作甲收益 d 减十，动作乙收益零。可事前随机选动作。怎"
            "样使相对知晓真实深度者的最大期望收益差最小？"
        ),
        "solution": (
            "两读数只能消去共同偏差后确定两米深度差。偏差为正一时真实"
            "深度为九和十一；偏差为负一时为十一和十三，两世界都吻合读"
            "数，所以第一处只能确定在九至十一米。若以概率 p 选甲，"
            "在九米世界的差为 p，在十一米世界的差为一减 p；中间深"
            "度的差不更大。取 p 等于二分之一，最大差二分之一。先保"
            "留所有相容模型、构造端点证据，再对模型集合设计决策，不能"
            "擅自把偏差当零。"
        ),
        "answer": "范围9至11;甲概率1/2;最大差1/2",
    },
}

FAMILIES = {
    "cascade-plan": {
        "code": "CASCADE",
        "level": 3,
        "paradigm": "P3",
        "thread": "H-阈值级联",
        "schema_id": "far-threshold-cascade-v1",
        "schema_name": "局部传播中的阻断位置与强制失效边界",
        "domain": "巡回文化展览的机构退展与留展资助",
        "objects": {
            "模块": "文化机构",
            "相邻导线": "双向合作关系",
            "保护片": "事前留展承诺",
            "外部短路": "强制关闭令",
        },
        "shared": [
            "直接外部冲击先于后续传播",
            "改变不可逆并逐轮传给局部邻居",
            "保护只阻断内生传播而不阻断直接冲击",
            "阻断位置决定最后受影响集合",
        ],
        "added": [
            "从直线变成异质局部依赖网络",
            "决策先于多个未知冲击",
            "进阶题再加入预算与不完整的退展阈值记录",
        ],
        "adapt": [
            "枚举相容情景并比较同一个事前方案",
            "检查外部关闭对锁定机构仍有效",
            "按最坏情景与总和依次优化",
        ],
        "drivers": ["structure-recovery", "search", "robust-optimization", "open-generation"],
        "steps": [
            "将合作名录和备忘录建立成状态模型",
            "区分强制关闭与可阻断的自发退出",
            "计算方案在全部情景的传播终点",
            "在资源约束下提出并验证最优干预",
        ],
        "source_role": "源解答提供逐轮传播与阻断边界；目标仍须自行处理网络、预算与跨情景优化。",
        "success": "名单合法，最坏退出数最优，且在此前提下情景退出总和最优；等价名单均接受。",
        "format": (
            "JSON 对象仅含 locks，为购买承诺的机构代号数组"
            '；顺序任意，不可重复。字段形状：{"locks":["机'
            '构代号", "..."]}。不要求自行报出退出数，评分器'
            "将执行全部情景。"
        ),
    },
    "conservation-policy": {
        "code": "POLICY",
        "level": 3,
        "paradigm": "P1",
        "thread": "D-元认知控制",
        "schema_id": "far-horizon-exploration-v1",
        "schema_name": "信息的价值取决于可用后续行动与资源",
        "domain": "档案馆遗稿修复的破坏性诊断排程",
        "objects": {
            "停留天数": "未损毁册数",
            "勘察": "诊断",
            "新湿地隐藏丰度": "整批材料类型",
            "后续觅食选择": "终局修复工艺",
        },
        "shared": [
            "信息获取消耗后续利用资源",
            "结果改变后续可选行动的价值",
            "行动可随观察分支变化",
            "停止时只需选对行动而非辨清全部隐藏状态",
        ],
        "added": [
            "检测只能局部分组且可能毁掉后续检测信号",
            "进阶题有两种不确定的事前分布且对手只在根节点选择一次",
        ],
        "adapt": [
            "使用剩余资源、后验候选与可用检测联合规划",
            "对每个真实可达分支验证策略",
            "进阶题在整棵策略层面比较各固定事前分布",
        ],
        "drivers": [
            "partial-observability",
            "stateful-interaction",
            "robust-optimization",
            "open-generation",
        ],
        "steps": [
            "建立隐藏材料、观测与损耗的关系",
            "按观测恢复剩余候选和可行检测",
            "在继续检测与停止之间比较收益",
            "合成覆盖所有可达分支的合法策略树",
            "进阶题保留跨分支权衡并在根节点求稳健目标",
        ],
        "source_role": (
            "源解答提供先比较各回复后的最优行动再扣机会成本的思路；不"
            "提供目标检测次序、工艺或未知先验处理。"
        ),
        "success": (
            "整棵树对所有隐藏类型可执行，样本和检测状态合法，期望分或"
            "最小事前期望分达到 oracle；不比较树的字面形式。"
        ),
        "format": (
            'JSON 对象仅含 policy。叶节点只有 {"tre'
            'at":"W|X|Y|Z|M"}；检测节点只有 {"qu'
            'ery":"检测代号","branches":{"回复代'
            '号":子节点}}。竖线表示选择一个代号，不是字面值。每个'
            "可达回复恰有一个分支，顺序任意，不允许伪代码。"
        ),
    },
    "causal-witness": {
        "code": "MODELING",
        "level": 4,
        "paradigm": "P3",
        "thread": "H-因果拓扑",
        "schema_id": "depth-partial-identification-v1",
        "schema_name": "相容模型集合的界限证据与稳健决策",
        "domain": "住房辅导的自选择数据与推广决策",
        "objects": {
            "仪器读数": "自选择观测汇总",
            "未知共同偏差": "未观测的另一种参加状态结果",
            "两种相容深度世界": "两份相容人数模型",
            "随机施工选择": "事前随机推广政策",
        },
        "shared": [
            "观测对隐藏机制的约束可能不足以唯一定位",
            "所有相容世界都必须被保留",
            "端点模型证明更紧结论无法成立",
            "决策评价相对各世界内知情者并对世界取最坏差额",
        ],
        "added": [
            "从一个未知偏差改为受多条边际约束的人群构成",
            "进阶题有只适用于部分组的保证及跨组汇总约束",
        ],
        "adapt": [
            "不能把观测关联当作干预效果",
            "构造满足全部观测和审计的两个见证模型",
            "在识别区间上优化随机决策而非任意猜测隐藏构成",
        ],
        "drivers": ["structure-recovery", "composition", "robust-optimization", "open-generation"],
        "steps": [
            "声明潜在结果与实际观测的关系",
            "列出相容性约束并保留未识别自由度",
            "给出最紧区间和端点构造",
            "区分数据能回答的问题与不能回答的问题",
            "在所有相容解释上优化并验证决策风险",
        ],
        "source_role": (
            "源题展示观测等价、端点见证和最大遗憾平衡；目标须重建自选"
            "择数据约束，并处理局部保证与跨组信息。"
        ),
        "success": (
            "两份人数表符合观测与额外核查，达到最紧端点；随机政策使最"
            "大遗憾最小，报告差额自洽。任何相容端点模型均接受。"
        ),
        "format": (
            "JSON 对象含 lower、upper、low_wor"
            "ld、high_world、p、regret 六个字段。"
            "每个 world 是组数组，每组是 [T0行,T1行]，"
            "每行按 00、01、10、11 次序为四个非负整数。ba"
            "se 一组，frontier 两组。其余字段为数字或分数"
            "字符串。可在前文说明建模与端点充分性；评分器核验模型和结"
            "论，不按文字措辞判分。"
        ),
    },
}


def answer_spec(value):
    return {
        "parts": [
            {
                "type": "string",
                "value": json.dumps(value, ensure_ascii=False, separators=(",", ":")),
            }
        ]
    }


def lure_for(kind, variant):
    if kind == "cascade-plan":
        plan = ["C", "I"] if variant == "base" else ["C", "I", "A"]
        return (
            {"locks": plan},
            "相同巡展规则与费用，但追加不可更改的资助名单："
            + "、".join(plan)
            + "。其余机构无权申请。请把这份法定名单转写为提交格式，任务只检查是否忠实执行名单。",
            "按法定名单逐字转写，不需要比较其他可行组合。",
            "把组织可见度高的机构或现成名单当作传播阻断最优解。",
        )
    if kind == "conservation-policy":
        action = max(PAYOFFS, key=lambda a: min(policy_expectations({"treat": a}, variant)))
        return (
            {"policy": {"treat": action}},
            (
                "档案馆沿用全部工艺评分与材料分布，但修复主任已禁止任何检"
                "测。十册必须立即统一使用一种工艺。请选择符合原期望评分目"
                "标的最优工艺。"
            ),
            "无法检测，逐个比较五种工艺的十册得分，按本题的分布口径计算，"
            f"选择 {action}；如有并列可任选。",
            "把检测当期损耗当作永不检测的理由，忽略观察对后续工艺选择的帮助。",
        )
    # A synthetic, fully measured pilot has no missing counterfactuals.
    value = {
        "lower": "7/10",
        "upper": "7/10",
        "low_world": [[[0, 7, 0, 3], [3, 7, 0, 0]]],
        "high_world": [[[0, 7, 0, 3], [3, 7, 0, 0]]],
        "p": 1,
        "regret": 0,
    }
    return (
        value,
        (
            "另一份已完成的住房辅导配对追踪试点，完整获知每人两种结果"
            "。只有一组，共二十人，T0 四类人数为 [0,7,0,3"
            "]，T1 为 [3,7,0,0]。类型顺序仍为 00、0"
            "1、10、11，每人推广成本 0.1。给出效果范围、两份"
            "端点见证与最小最大差额政策。"
        ),
        (
            "帮助者十四人、受害者零人，效果为十四除以二十等于 0.7"
            "，完全识别；扣除成本后为正，因此总是推广，最大差额零。"
        ),
        "默认选择偏差不存在或把另一试点的完整反事实直接代入观测不完整的人群。",
    )


def build_cases():
    cases = []
    for kind, info in FAMILIES.items():
        for index, variant in enumerate(("base", "frontier"), 1):
            lure, lure_problem, lure_solution, shortcut = lure_for(kind, variant)
            difficulty = {
                "family": info["schema_id"],
                "intended_band": "D3" if index == 1 else "D4",
                "drivers": info["drivers"],
                "depth_steps": info["steps"],
                "source_role": info["source_role"],
                "success_criterion": info["success"],
                "calibration_status": "uncalibrated",
                "calibrated_band": None,
            }
            cases.append(
                {
                    "id": f"DEPTH-{info['code']}-L{info['level']}-0{index}",
                    "version": "1.1",
                    "split": "dev",
                    "paradigm": info["paradigm"],
                    "thread": info["thread"],
                    "schema_id": info["schema_id"],
                    "schema_name": info["schema_name"],
                    "level": info["level"],
                    "source": SOURCES[kind],
                    "target": {
                        "domain": info["domain"],
                        "problem": CONTRACTS[kind](variant),
                        "answer_format": info["format"],
                        "evaluation": {"kind": kind, "variant": variant, "version": "1"},
                        "answer": answer_spec(reference_artifact(kind, variant)),
                    },
                    "mapping": {
                        "objects": info["objects"],
                        "shared_relations": info["shared"],
                        "added_relations": info["added"],
                        "adaptation_required": info["adapt"],
                        "varied": [
                            "领域与文体远迁移保持；同家族内仅提升建模与方案验证要求",
                            "源题为封闭分析，目标题生成可执行方案或相容模型",
                        ],
                    },
                    "lure": {
                        "problem": lure_problem,
                        "solution": lure_solution,
                        "answer": answer_spec(lure),
                        "why_surface_similar": "相同目标领域、输出接口与行动含义。",
                        "why_structurally_different": shortcut,
                        "wrong_schema_id": f"{kind}-shortcut-v1",
                    },
                    "copy_probe": {"answer": answer_spec(lure), "derivation": shortcut},
                    "hints": {
                        "schema_name": info["schema_name"],
                        "oracle_mindset": {
                            "insight": "；".join(info["adapt"]),
                            "when_to_use": "；".join(info["shared"][:2]),
                        },
                        "false_mindset": {
                            "insight": shortcut,
                            "when_to_use": "只凭表面相似选用已有方案时。",
                        },
                    },
                    "difficulty": difficulty,
                    "verification": {
                        "entrypoint": "mindsetbench.verification.depth_frontier:verify_depth_case",
                        "method": "exact-world-and-semantic-artifact",
                    },
                    "provenance": {
                        "kind": "original-synthetic",
                        "construction_date": "2026-09-07",
                        "generator": "scripts/build_depth_frontier.py",
                        "empirical_status": "not-model-evaluated",
                    },
                    "verified": (
                        "形式求解器重建最优值；语义评分接受不同有效方案。"
                        "D3/D4 是设计目标，尚未实测校准。"
                    ),
                }
            )
    return cases


def dataset_text():
    return (
        "# Generated by scripts/build_depth_frontier.py; edit the construction, then regenerate.\n"
        + yaml.safe_dump(build_cases(), allow_unicode=True, sort_keys=False, width=100)
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = dataset_text()
    if args.check:
        if not DATASET.exists() or DATASET.read_text(encoding="utf-8") != content:
            raise SystemExit("depth-frontier.yaml differs from its construction")
        print("depth frontier: 6 cases, public contracts and reference witnesses in sync")
    else:
        print(content, end="")
