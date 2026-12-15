"""CrossMind task adapters. Evaluate bounded expressions, never arbitrary Python."""

import ast
import json
import operator
import struct
import zlib
from functools import lru_cache
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "data" / "crossmind100"
OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.BitAnd: operator.and_,
    ast.BitOr: operator.or_,
    ast.BitXor: operator.xor,
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.Gt: operator.gt,
    ast.LtE: operator.le,
    ast.GtE: operator.ge,
}
INPUTS = tuple(product(range(16), repeat=3))


def expression(text):
    if not isinstance(text, str) or len(text) > 240:
        raise ValueError("invalid length")
    node = ast.parse(text.strip(), mode="eval").body
    if len(list(ast.walk(node))) > 90:
        raise ValueError("too large")

    def parse(n):
        if isinstance(n, ast.Name) and n.id in ("x", "y", "z"):
            return operator.itemgetter(("x", "y", "z").index(n.id))
        if isinstance(n, ast.Constant) and type(n.value) is int and 0 <= n.value <= 255:
            return lambda _: n.value
        if isinstance(n, ast.IfExp):
            test, yes, no = map(parse, [n.test, n.body, n.orelse])
            return lambda s: yes(s) if test(s) else no(s)
        if isinstance(n, ast.Compare) and len(n.ops) == 1:
            a, b, op = n.left, n.comparators[0], n.ops[0]
        elif isinstance(n, ast.BinOp):
            a, b, op = n.left, n.right, n.op
        else:
            raise ValueError("unsupported syntax")
        fn = OPS[type(op)]
        lft = parse(a)
        rgt = parse(b)

        def apply(s):
            v = fn(lft(s), rgt(s))
            if abs(v) > 2**31:
                raise ValueError("intermediate out of range")
            return int(v)

        return apply

    return parse(node)


def render(ops, code):
    if not isinstance(code, str) or not code or len(code) > 6 or len(set(code)) != len(code):
        raise ValueError("invalid program")
    pixels = [0] * 64
    for ch in code:
        op, mask = ops[ch]
        for pos in mask:
            pixels[pos] = 1 - pixels[pos] if op == "X" else int(op)
    return pixels


def png(pixels):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    raw = bytearray()
    for y in range(256):
        raw.append(0)
        for x in range(256):
            raw.append(
                149 if min(x % 32, y % 32) == 0 else (24 if pixels[y // 32 * 8 + x // 32] else 248)
            )
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 256, 256, 8, 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


class Episode:
    """One hidden row. Only step's return value is observable by the participant."""

    def __init__(self, task, index):
        self.row = task["states"][index]
        self.fees = task["fees"]
        self.used = set()
        self.done = False
        self.cost = 0

    def step(self, action):
        if self.done:
            raise ValueError("episode ended")
        if isinstance(action, str) and action in ("A", "B", "C"):
            self.done = True
            return {"correct": action == self.row[1], "spent": self.cost}
        if type(action) is not int or action not in range(len(self.fees)) or action in self.used:
            raise ValueError("invalid query")
        self.used.add(action)
        self.cost += self.fees[action]
        return self.row[0][action]


def policy(task):
    states = task["states"]
    fees = task["fees"]

    @lru_cache(None)
    def visit(ids):
        labels = {states[i][1] for i in ids}
        if len(labels) == 1:
            return 0, next(iter(labels))
        options = []
        for q, c in enumerate(fees):
            groups = [tuple(i for i in ids if states[i][0][q] == b) for b in "01"]
            if all(groups):
                a, b = map(visit, groups)
                options.append((c + max(a[0], b[0]), [q, a[1], b[1]]))
        return min(options, key=lambda x: x[0])

    return visit(tuple(range(len(states))))


def replay(task, tree):
    costs = []
    for i in range(len(task["states"])):
        env = Episode(task, i)
        node = tree
        while isinstance(node, list):
            if len(node) != 3 or type(node[0]) is not int:
                raise ValueError("bad branch")
            node = node[1 + int(env.step(node[0]))]
        if not isinstance(node, str) or not env.step(node)["correct"]:
            raise ValueError("bad action")
        costs.append(env.cost)
    return max(costs)


def grade(row, answer):
    track = row["track"]
    t = row["task"]
    if track == "open":
        raise ValueError("Independent review required")
    try:
        if track in ("write", "repair"):
            got = expression(answer)
            want = expression(row["answer"])
            return all(got(s) == want(s) for s in INPUTS)
        if track == "image":
            return len(answer) == len(row["answer"]) and render(t["ops"], answer) == row["pixels"]
        if track == "interactive":
            return replay(t, answer) == row["budget"]
        return isinstance(answer, str) and answer.strip().replace("；", ";") == row["answer"]
    except (KeyError, ValueError, SyntaxError, TypeError, ArithmeticError, RecursionError):
        return False


def prompt(row, condition="target-only"):
    if row["track"] == "open":
        raise ValueError("use build_open_prompt")
    refs = {
        "target-only": [],
        "with-source": ["source"],
        "with-lure": ["lure"],
        "with-both": ["source", "lure"],
    }
    keys = refs[condition]
    if row["order"] == 1:
        keys = keys[::-1]
    prefix = "".join(
        "例题：" + row[k]["problem"] + "\n解答：" + row[k]["solution"] + "\n" for k in keys
    )
    return {"text": prefix + "目标题：" + row["question"], "image": row.get("image")}


def load():
    return {
        r["id"]: r
        for r in map(json.loads, (ROOT / "all.jsonl").read_text(encoding="utf8").splitlines())
    }
