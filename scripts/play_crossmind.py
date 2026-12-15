"""Local terminal adapter for CrossMind episodes, PNG rendering and answer checks."""

import argparse
import json
from pathlib import Path
from secrets import randbelow

from mindsetbench.crossmind import ROOT, Episode, grade, load, png, prompt, render
from mindsetbench.models.prompt import Condition
from mindsetbench.open_tasks import build_open_prompt, load_open_suite


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("case")
    parser.add_argument(
        "--condition",
        default="target-only",
        choices=["target-only", "with-source", "with-lure", "with-both"],
    )
    parser.add_argument("--render", type=Path)
    parser.add_argument("--tree", action="store_true")
    args = parser.parse_args()
    r = load()[args.case]
    t = r["task"]
    if r["track"] == "open":
        if args.condition not in ("target-only", "with-source"):
            parser.error("unsupported open condition")
        suite = load_open_suite(ROOT / t["suite"])
        task = next(o for o in suite.tasks if o.id == t["task_id"])
        print(build_open_prompt(suite, task, Condition(args.condition), "initial").user)
        first = input("初稿（单行）> ")
        print(build_open_prompt(suite, task, Condition(args.condition), "revision", first).user)
        print("请提交修订稿供独立评审。")
        return
    p = prompt(r, args.condition)
    print(p["text"])
    if p["image"]:
        print(ROOT / p["image"])
    if r["track"] == "interactive" and not args.tree:
        episode = Episode(t, randbelow(len(t["states"])))
        while not episode.done:
            s = input("0-5 / A-C > ").strip()
            try:
                print(episode.step(int(s) if s.isdigit() else s))
            except ValueError:
                print("非法或重复动作")
        return
    text = input("> ").strip()
    answer = json.loads(text) if r["track"] == "interactive" else text
    print(int(grade(r, answer)))
    if args.render and r["track"] == "image":
        with args.render.open("xb") as f:
            f.write(png(render(t["ops"], answer)))


if __name__ == "__main__":
    main()
