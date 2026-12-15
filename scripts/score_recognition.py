"""Score one track or a full set of independent recognition responses."""

import argparse
import json
from pathlib import Path

from mindsetbench.recognition import ROOT, evaluate, read


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("results", type=Path)
    parser.add_argument("--task", choices=["pair", "retrieve", "map", "schema", "cluster"])
    args = parser.parse_args()
    rows = [r for r in read(ROOT / "keys.jsonl") if not args.task or r["task"] == args.task]
    print(json.dumps(evaluate(rows, read(args.results)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
