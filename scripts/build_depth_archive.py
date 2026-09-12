"""Construct archival abduction/inquiry candidates, with an executable public contract."""

from pathlib import Path

import yaml
from build_depth_frontier import answer_spec

from mindsetbench.verification.archive_worlds import (
    archive_contract,
    archive_lure,
    archive_reference,
)

DATASET = Path(__file__).resolve().parents[1] / "data/v1/depth-archive.yaml"
SCHEMA = "depth-abductive-inquiry-v1"
SOURCE = {
    "domain": "固件配置的冲突诊断",
    "problem": (
        "固件有 X、Y、Z 三个开关，用此顺序的三位 0/1 编码配置。"
        "硬约束为打开的开关数必须是奇数。一次测试产生三个报告包："
        "甲说 X 和 Y 都开，撤回代价一；乙说 X 和 Y 都关，撤回代价一；丙说 Z 开，撤回代价二。"
        "同一包内任一项与配置冲突必须整包撤回，只付一次代价；包内多项不是独立证据。"
        "请找最低撤回代价，说明 X 与 Z 能否确定。之后只能读取一个开关，"
        "目的是决定 X 是否开；该读 X 还是 Z？"
    ),
    "solution": (
        "甲乙互斥，因此至少撤回一个，代价下界一。配置 001 只撤甲，111 只撤乙，都满足奇数约束，"
        "都达到下界；另外两个合法配置 010、100 都要付四。"
        "最低代价是一，全部最优配置只有 001 与 111。"
        "它们的 Z 都开，X 却不同，所以 Z 已确定，X 不能由现有报告确定。"
        "应读 X；读取两解释中相同的 Z 不会帮助行动。"
        "先修复全局冲突，再保留全部同样最优的解释，用反例阻止过度确定；查证应区分关心的结论，不必重复确认已知信息。"
    ),
    "answer": "最低代价1;Z必开;X未定;读X",
}


def build_archive_cases():
    cases = []
    for i, variant in enumerate(("base", "frontier"), 1):
        lure = archive_lure(variant)
        adaptation = [
            "把不同文体中的回忆句重建成可兼容的完整时间顺序，而非按篇数投票",
            "整组撤回关联材料，比较全部最小代价修复，不能任取单一叙事",
            "为必然性和可能性提供最优年表见证，再合成针对展签的查证策略",
            "进阶题追踪查证导致的后续登记簿失效与不同回复分支",
        ]
        shortcut = (
            "把已有权威单一年表的确定性，直接迁移到只有冲突回忆、允许多个同样最省解释的新展览。"
        )
        cases.append(
            {
                "id": f"DEPTH-ARCHIVE-L4-0{i}",
                "version": "1.1",
                "split": "dev",
                "paradigm": "P7",
                "thread": "H-证据一致性与主动查证",
                "schema_id": SCHEMA,
                "schema_name": "最小修复后的多解释推理与决策相关查证",
                "level": 4,
                "source": SOURCE,
                "target": {
                    "domain": "地方史料展的冲突叙事与查证策划",
                    "problem": archive_contract(variant),
                    "evaluation": {"kind": "archive-inquiry", "variant": variant, "version": "1"},
                    "answer": answer_spec(archive_reference(variant)),
                    "answer_format": (
                        "JSON 顶层仅含 cost（非负整数）、order（八个事件代号按发生顺序排列）、"
                        "withdraw（撤回组名数组）、claims、inquiry。"
                        "claims 以诉求先行、调停先行、舆论先行、补偿先行为键，"
                        "每项仅含 status、true_world、false_world；"
                        "status 是 true/false/undetermined 三个字符串之一，"
                        "world 是完整八事件年表或 null。"
                        "inquiry 的停止节点仅含 possible（组合代号数组）；"
                        "查询节点仅含 ask（两个事件代号数组）、yes、no，"
                        "yes/no 各为下一节点。顺序和各证据年表可以不同，只要语义正确。"
                    ),
                },
                "mapping": {
                    "objects": {
                        "开关配置": "完整候选年表",
                        "报告包": "同源史料组",
                        "硬件合法性": "不可撤回的时间事实",
                        "读一个开关": "比较两个独立登记簿",
                        "决定X状态": "区分与展签有关的叙事组合",
                    },
                    "shared_relations": [
                        "证据之间可能存在无法局部消除的全局冲突",
                        "同源多条断言需要整体处理而非独立计票",
                        "最小代价的多个相容解释都必须保留",
                        "一个最优解释不代表该解释中的所有结论都是必然",
                        "新查证的价值来自它是否区分关心的结论",
                    ],
                    "added_relations": [
                        "从布尔配置改为事件全排列与不等式约束",
                        "从单次直接读数改为无回复矩阵的比较查询合成",
                        "进阶题增加状态改变、部分印记不可读与多层完整策略",
                    ],
                    "adaptation_required": adaptation,
                    "varied": [
                        "源为固件测试，目标为多种史料叙述",
                        "源只分析配置，目标同时生成修复年表、反例和查证策略",
                    ],
                },
                "lure": {
                    "problem": (
                        "另一个史料展已得到唯一、完整且必须采用的签章年表：罢工、封港、登报、请愿、调停、撤令、复工、赔付。"
                        "回忆稿只作附录，无须撤回、无代价，不存在其他合法解释。仍回答相同四句展签并安排查证；"
                        + (
                            "组合含诉求与调停两项。"
                            if variant == "base"
                            else "组合含诉求、调停与舆论三项。"
                        )
                    ),
                    "solution": (
                        "直接依签章年表判定四句，存在的一侧用该年表作证，"
                        "不存在的一侧填 null；代价零、撤回名单空，无需再查。"
                    ),
                    "answer": answer_spec(lure),
                    "why_surface_similar": "同样的事件、展签、年表与查证输出接口。",
                    "why_structurally_different": shortcut,
                    "wrong_schema_id": "single-authority-timeline-v1",
                },
                "copy_probe": {"answer": answer_spec(lure), "derivation": shortcut},
                "hints": {
                    "schema_name": "最小修复后的多解释推理与决策相关查证",
                    "oracle_mindset": {
                        "insight": "；".join(adaptation),
                        "when_to_use": "相互矛盾而又存在同源复制的记录，及无法唯一识别的展签。",
                    },
                    "false_mindset": {
                        "insight": shortcut,
                        "when_to_use": "把一份现成年表当作唯一解释时。",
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
                    "depth_steps": [
                        *adaptation,
                        "核验每个停止分支的可能组合恰好完整，且最坏查证目标最优",
                    ],
                    "source_role": (
                        "迁移整组修复、多解释见证和决策相关查询；"
                        "目标需重建全新的时序模型与查证状态。"
                    ),
                    "success_criterion": (
                        "最小修复年表合法；四句的必然性/可能性与全部见证正确；"
                        "查证策略可执行且最优。"
                    ),
                    "calibration_status": "uncalibrated",
                    "calibrated_band": None,
                },
                "verification": {
                    "entrypoint": "mindsetbench.verification.depth_archive:verify_archive_case",
                    "method": "exact-abduction-and-inquiry-policy",
                },
                "provenance": {
                    "kind": "original-synthetic",
                    "construction_date": "2026-09-08",
                    "generator": "scripts/build_depth_archive.py",
                    "empirical_status": "not-model-evaluated",
                },
                "verified": (
                    "最小整组修复、完整年表集合、反例与查询策略均可执行验证；L4 暂定，D4 尚未校准。"
                ),
            }
        )
    return cases


def dataset_text():
    return "# Generated by scripts/build_depth_archive.py.\n" + yaml.safe_dump(
        build_archive_cases(), allow_unicode=True, sort_keys=False, width=100
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text = dataset_text()
    if args.check:
        if DATASET.read_text(encoding="utf-8") != text:
            raise SystemExit("depth-archive.yaml differs from construction")
        print("depth archive: 2 cases in sync")
    else:
        print(text, end="")
