"""Print verified open-cohort counts without credentials, requests or database writes."""

import argparse
import json

from mindsetbench.open_replication import summarize_replication


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", nargs=2, action="append", required=True,
                        metavar=("DATABASE", "EXPERIMENT_ID"))
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    print(json.dumps(summarize_replication(
        args.cohort, allow_partial=args.allow_partial
    ), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
