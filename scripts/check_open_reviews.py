"""Validate external review records against immutable two-stage answers, read-only."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from mindsetbench.open_runner import export_open
from mindsetbench.open_tasks import DIMENSIONS, OpenReview, validate_review


def check_reviews(database, experiment_id, raw_reviews):
    report = export_open(database, experiment_id, blinded=True)
    if not isinstance(raw_reviews, list):
        raise ValueError("review file must be a JSON list")
    episodes = {e["episode_id"]: e for e in report["episodes"]}
    grouped = defaultdict(list)
    seen = set()
    for raw in raw_reviews:
        review = OpenReview.model_validate(raw)
        if review.episode_id not in episodes:
            raise ValueError("review names an unknown episode")
        episode = episodes[review.episode_id]
        if episode["collection_status"] != "complete":
            raise ValueError("an incomplete episode cannot receive full semantic review")
        key = review.episode_id, review.reviewer_id.strip()
        if not key[1] or key in seen:
            raise ValueError("empty or duplicate reviewer identity within an episode")
        seen.add(key)
        validate_review(
            review,
            episode["answers"]["initial"]["text"],
            episode["answers"]["revision"]["text"],
            report["suite_sha256"],
        )
        grouped[review.episode_id].append(review)
    output = []
    for episode_id, reviews in sorted(grouped.items()):
        independent = [r for r in reviews if r.role == "independent-human"]
        dimensions = {}
        for dimension in DIMENSIONS:
            scores = [
                next(s.score for s in r.scores if s.dimension == dimension) for r in independent
            ]
            dimensions[dimension] = {
                "independent_scores": scores,
                "disagreement": len(set(scores)) > 1,
            }
        output.append(
            {
                "episode_id": episode_id,
                "independent_reviewer_count": len(independent),
                "author_diagnostic_count": sum(r.role == "author-diagnostic" for r in reviews),
                "double_review_available": len(independent) >= 2,
                "requires_adjudication": len(independent) >= 2
                and any(d["disagreement"] for d in dimensions.values()),
                "dimensions": dimensions,
            }
        )
    return {
        "suite_sha256": report["suite_sha256"],
        "validated_reviews": sum(len(v) for v in grouped.values()),
        "completed_episodes": report["completed_episodes"],
        "episodes_with_two_independent_reviews": sum(e["double_review_available"] for e in output),
        "accuracy": None,
        "episodes": output,
        "limitation": "Identity/independence are reviewer attestations, not code-verified facts. "
        "Validation checks provenance, not truth or quality of judgements. "
        "All source conditions remain hidden here. Adjudication is not automatic.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    parser.add_argument("--experiment-id", required=True)
    parser.add_argument("--reviews", required=True)
    args = parser.parse_args()
    with Path(args.reviews).open(encoding="utf-8") as handle:
        reviews = json.load(handle)
    print(
        json.dumps(
            check_reviews(args.database, args.experiment_id, reviews), ensure_ascii=False, indent=2
        )
    )


if __name__ == "__main__":
    main()
