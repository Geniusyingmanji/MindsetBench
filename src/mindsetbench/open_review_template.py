"""Blank review forms from verified frozen answers, never synthetic reviews."""

from pathlib import Path

from mindsetbench.open_review_packet import build_review_packet
from mindsetbench.open_tasks import DIMENSIONS


def build_review_template(database: str | Path, experiment_id: str) -> list[dict]:
    """Read-only, complete-collection-only forms with no score or identity defaults.

    The nulls and blank quotations intentionally fail OpenReview validation until
    a reviewer supplies actual judgements and honestly declares their role.
    Use alongside the corresponding public review packet, not author diagnostics.
    """
    packet = build_review_packet(database, experiment_id)
    return [
        {
            "episode_id": episode["episode_id"],
            "suite_sha256": packet["suite_sha256"],
            "initial_sha256": episode["answers"]["initial"]["sha256"],
            "revision_sha256": episode["answers"]["revision"]["sha256"],
            "reviewer_id": None,
            "role": None,
            "condition_label_hidden": packet["condition_labels_hidden"],
            "scores": [
                {
                    "dimension": dimension,
                    "score": None,
                    "rationale": "",
                    "initial_quote": "",
                    "revision_quote": "",
                }
                for dimension in DIMENSIONS
            ],
            "contested_points": [],
        }
        for episode in packet["episodes"]
    ]
