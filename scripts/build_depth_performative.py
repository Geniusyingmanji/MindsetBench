"""Emit paired mechanism-learning cases; --check never mutates frozen data."""

import argparse
from pathlib import Path

import yaml
from build_depth_frontier import answer_spec

from mindsetbench.verification.performative_worlds import contract, reference

DATASET = Path(__file__).resolve().parents[1] / "data/v1/depth-performative.yaml"
SCHEMA = "depth-performative-inquiry-v1"
SOURCE = {
    "domain": "光敏材料的一次性测量与封装",
    "problem": "一片光敏材料当前可能处于暗态或亮态，无其他信息。闪光检测准确报告检测前的状态，"
    "但每次闪光随后必将材料从暗变亮或从亮变暗。只能检测一次，随后立即选暗态专用封装或亮态专用封装。"
    "如何保证封装匹配？直接按读数同名选封装是否正确？",
    "solution": "必须把信息与测量造成的状态改变一起处理。"
    "报告暗时，检测后的实物已变亮，应选亮态封装；"
    "报告亮时应选暗态封装。按旧读数同名封装总会错。两种初态都验证后，这套条件策略才有保证。"
    "不是所有观测都是被动读取；后续行动应针对每个相容解释经过干预后的状态，而不是干预前的快照。",
    "answer": "报告暗选亮态封装;报告亮选暗态封装",
}
LURE = {"model_count": 1, "countermodels": [], "policy": {"fund": []}, "worst_cost": 0}
STEPS = [
    "把访谈限制与缺少个体身份的计数记录联合转为相容行为机制",
    "用两组满足所有旧记录的完整规则展示同一补贴提案仍有不同后果",
    "合成约定席、约定值和计数对，不能从预填回复矩阵挑选",
    "逐回复保留每个固定机制及其各自真实状态，区分模型筛选与状态演化",
    "同时比较试探的信息价值、状态改变和后续三期补贴撤除的成本",
    "验证所有相容世界的终局成本，并与全策略空间的最坏成本下界相符",
]


def build_cases():
    result = []
    for n, variant in enumerate(("base", "frontier"), 1):
        result.append(
            {
                "id": f"DEPTH-PERFORMATIVE-L4-0{n}",
                "version": "1.1",
                "split": "dev",
                "paradigm": "P8",
                "thread": "K-干预反馈与机制学习",
                "schema_id": SCHEMA,
                "schema_name": "干预既改变信息也改变被决策状态",
                "level": 4,
                "source": SOURCE,
                "target": {
                    "domain": "文学节协作机制的试探与补贴设计",
                    "problem": contract(variant),
                    "evaluation": {
                        "kind": "performative-policy",
                        "variant": variant,
                        "version": "1",
                    },
                    "answer": answer_spec(reference(variant)),
                    "answer_format": "JSON 顶层仅含 model_count（整数）、"
                    "countermodels（两组完整规则的数组）、"
                    "policy、worst_cost（整数）。每组规则以撰稿、译制、剧场、志愿为键，每席的值"
                    "仅含 watch（参考席代号）与 mode（字符串 follow 或 avoid）。"
                    "策略停止节点仅含 fund（零至两个不同席代号的数组）；试探节点仅含 "
                    "force（[席代号,整数0或1]）、read（两个不同席代号的数组）、then。"
                    "then 以可达计数的字符串0、1或2为键，值为后续节点；必须且只包含可达分支。"
                    "不同合法见证和最优策略都接受；不提交程序代码。",
                },
                "mapping": {
                    "objects": {
                        "未知的检测前材料态": "旧记录相容的固定机制及当前参与态",
                        "闪光": "试探性约定与局部计数",
                        "检测报告": "计数回复",
                        "封装选择": "按观测选择后续补贴",
                    },
                    "shared_relations": [
                        "行动前的不确定性必须保留而不能猜一个解释",
                        "观测信息与干预后的真实状态需要分开",
                        "条件策略要在所有相容初始解释中有效",
                        "同一固定机制必须同时解释回复并预测干预后的状态",
                    ],
                    "added_relations": [
                        "目标还需逆向推断多方依赖与跟随或避同规则",
                        "试探自己合成并只返回局部计数",
                        "复位与不复位控制实验区分信息学习和状态引导",
                        "终局补贴撤除后仍需向前推演才能计损",
                    ],
                    "adaptation_required": STEPS,
                    "varied": [
                        "材料测量的单步口头策略到协作制度的逆模型与方案生成",
                        "源不包含目标的规则集合、相容数量或最优策略模板",
                    ],
                },
                "lure": {
                    "problem": "另一个文学节已签好无条件承诺：四席从现在起每一期都参与，"
                    "任何试探都不改变这一点。"
                    "机制完全已知，只有一种，不必给不同反事实见证，countermodels 填空数组。"
                    "试探仍每次一分、每席补贴两分，缺席损失与原格式相同，怎样使最坏成本最小？",
                    "solution": (
                        "无不确定性，也不会缺席。直接停止、不补贴，总成本零，已达到非负成本下界。"
                    ),
                    "answer": answer_spec(LURE),
                    "why_surface_similar": "同样的文学节参与席、补贴和策略输出。",
                    "why_structurally_different": (
                        "无条件承诺没有内生依赖，观测也不再改变后续状态。"
                    ),
                    "wrong_schema_id": "unconditional-commitment-v1",
                },
                "copy_probe": {
                    "answer": answer_spec(LURE),
                    "derivation": "把无条件承诺下的零成本方案复制到依赖状态的未知机制。",
                },
                "hints": {
                    "schema_name": "干预既改变信息也改变被决策状态",
                    "oracle_mindset": {
                        "insight": "；".join(STEPS),
                        "when_to_use": "局部反馈不能唯一识别机制，且试探会改变后续状态。",
                    },
                    "false_mindset": {
                        "insight": "把记录中的旧状态当成干预后仍然不变的保证。",
                        "when_to_use": "误把内生响应当成无条件承诺。",
                    },
                },
                "difficulty": {
                    "family": SCHEMA,
                    "intended_band": "D4",
                    "drivers": [
                        "structure-recovery",
                        "composition",
                        "search",
                        "partial-observability",
                        "open-generation",
                    ],
                    "depth_steps": STEPS,
                    "source_role": (
                        "只帮助区分观测前后状态与逐解释验证；不会代做机制恢复或策略优化。"
                    ),
                    "success_criterion": (
                        "相容机制数量及反事实见证正确；策略在全部世界合法，最坏总成本真实且最优。"
                    ),
                    "calibration_status": "uncalibrated",
                    "calibrated_band": None,
                },
                "verification": {
                    "entrypoint": (
                        "mindsetbench.verification.depth_performative:verify_performative_case"
                    ),
                    "method": "inverse-mechanisms-and-belief-state-control",
                },
                "provenance": {
                    "kind": "original-synthetic",
                    "construction_date": "2026-09-08",
                    "generator": "scripts/build_depth_performative.py",
                    "empirical_status": "not-model-evaluated",
                },
                "verified": (
                    "有限隐藏机制、逐世界状态演化与全策略优化可执行验证；L4 暂定，D4 等待实测。"
                ),
            }
        )
    return result


def dataset_text():
    return "# Generated by scripts/build_depth_performative.py.\n" + yaml.safe_dump(
        build_cases(), allow_unicode=True, sort_keys=False, width=100
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text = dataset_text()
    if args.check:
        if DATASET.read_text(encoding="utf-8") != text:
            raise SystemExit("depth-performative.yaml differs from construction")
        print("depth performative: 2 cases in sync")
    else:
        print(text, end="")
