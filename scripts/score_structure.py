import argparse
import json
from pathlib import Path

from mindsetbench.structure_lab import evaluate


def read(path):
    return list(map(json.loads, path.read_text(encoding="utf8").splitlines()))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("results", type=Path)
    args = ap.parse_args()
    key = Path(__file__).resolve().parents[1] / "data" / "ultra" / "rule_key.jsonl"
    print(json.dumps(evaluate(read(key), read(args.results)), indent=2))
