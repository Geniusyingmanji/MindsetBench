"""Print blank, hash-bound review forms; no API, file writes or assigned grades."""

import argparse
import json

from mindsetbench.open_review_template import build_review_template


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    parser.add_argument("--experiment-id", required=True)
    args = parser.parse_args()
    print(json.dumps(
        build_review_template(args.database, args.experiment_id), ensure_ascii=False, indent=2
    ))


if __name__ == "__main__":
    main()
