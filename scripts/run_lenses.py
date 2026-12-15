"""Render the blind second stage or score a complete run. No API calls."""

import argparse
import json
from pathlib import Path

from mindsetbench.lenses import ROOT, evaluate, lines, read, solve_jobs


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["prepare", "score"])
    p.add_argument("picks", type=Path)
    p.add_argument("file", type=Path, help="New prompt file for prepare; responses for score")
    args = p.parse_args()
    rows = read(ROOT / "keys.jsonl")
    picks = read(args.picks)
    if args.action == "prepare":
        jobs, _ = solve_jobs(rows, picks)
        with args.file.open("x", encoding="utf8") as f:
            f.write(lines(jobs))
    else:
        print(json.dumps(evaluate(rows, picks, read(args.file)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
