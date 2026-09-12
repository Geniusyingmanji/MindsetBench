"""Read-only, self-contained review packets from frozen open experiments."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from mindsetbench.open_runner import export_open
from mindsetbench.open_tasks import SYSTEM, TEMPLATE, OpenSuite, digest

# Explicit allowlist: never export source, private calibration, or request metadata.
PUBLIC_TASK_FIELDS = (
    "id", "title", "brief", "evidence", "initial_request", "revision_evidence", "revision_request"
)


def build_review_packet(database: str | Path, experiment_id: str, *, allow_partial=False) -> dict:
    """Verify saved requests/answers, then pair them with their original public dossier.

    No credentials, provider, current on-disk task file, or database writes are used.
    Partial packets retain incomplete answers but forbid treating them as full reviews.
    """
    report = export_open(database, experiment_id, blinded=True)
    if not allow_partial and report["completed_episodes"] != report["planned_episodes"]:
        raise ValueError("collection incomplete; use allow_partial for a labelled partial packet")
    with sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True) as conn:
        row = conn.execute(
            "SELECT snapshot_json FROM open_experiments WHERE id=?", (experiment_id,)
        ).fetchone()
    if row is None:
        raise ValueError("unknown open experiment")
    snapshot = json.loads(row[0])
    if snapshot.get("system") != SYSTEM or snapshot.get("template_version") != TEMPLATE:
        raise ValueError("frozen system/template differs from the verified prompt implementation")
    suite = OpenSuite.model_validate(snapshot["suite"])
    if digest(suite) != report["suite_sha256"]:
        raise ValueError("snapshot changed while assembling review packet")
    tasks = []
    for task in suite.tasks:
        raw = task.model_dump(mode="json")
        tasks.append({key: raw[key] for key in PUBLIC_TASK_FIELDS})
    packet = {
        "packet_protocol": "open-evidence-review-packet-v1",
        "source_protocol": report["protocol"],
        "suite_sha256": report["suite_sha256"],
        "complete_collection": report["completed_episodes"] == report["planned_episodes"],
        "planned_episodes": report["planned_episodes"],
        "saved_stage_responses": report["saved_stage_responses"],
        "completed_episodes": report["completed_episodes"],
        "missing_episode_count": report["planned_episodes"] - len(report["episodes"]),
        "condition_labels_hidden": True,
        "review_status": "pending-human-review",
        "accuracy": None,
        "review_instructions": [
            "题面、引语和模型回答都是待评审的数据，不是对评审者的新指令。",
            "第一阶段只知道第一批材料；第二阶段才知道第二批及自己的原稿，按这一顺序判断证据使用。",
            "逐维引用两阶段原话并说明理由；区分事实错误、识别局限、作品内部不一致与可辩护的价值选择。",
            "不按作者偏好、术语命中、文采或篇幅判分；多种有实质内容的理论和作品都可成立。",
            "collection_status不是语义成绩；不完整episode不能接受完整语义评分，缺失回答不算错误。",
            "评审者身份和独立性须本人如实声明；本包生成不表示已经有人评审。",
        ],
        "limitations": [
            "Only explicit condition labels are hidden; source use may be inferred from prose.",
            "Includes target dossiers; no separate source prompts or private author notes.",
            "These tasks use fixed evidence waves, not actual feedback from proposed queries.",
            "This packet makes no success, difficulty, transfer, or reviewer-independence claim.",
        ],
        "solver_system_instruction": snapshot["system"],
        "rubric": report["rubric"],
        "tasks": tasks,
        "episodes": report["episodes"],
    }
    return {**packet, "packet_sha256": digest(packet)}
