"""Print a self-contained, condition-label-hidden open review packet; no writes or API."""

import argparse
import json

from mindsetbench.open_review_packet import build_review_packet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    parser.add_argument("--experiment-id", required=True)
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    packet = build_review_packet(
        args.database, args.experiment_id, allow_partial=args.allow_partial
    )
    print(json.dumps(packet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
