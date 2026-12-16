"""Adaptive counterexample trials. Only the observed label crosses the feedback boundary."""

from collections import defaultdict
from statistics import mean

ARMS = ("active", "control", "oracle")
LABELS = "ABCD"


def query_prompt(row):
    return (
        row["setup"] + "\n请先输出所有与示范相容的规则字母（升序），再自行构造一个未见输入，"
        "使剩余规则对它预测不同。优先最小化输入成本，平手均可。仅答 字母串;六位输入。"
    )


def parse_query(row, raw):
    parts = raw.strip().replace("；", ";").split(";")
    if len(parts) != 2:
        return "", None
    label, bits = map(str.strip, parts)
    if (
        len(bits) != 6
        or set(bits) - set("01")
        or bits in row["observed"]
        or bits in row["target_inputs"]
    ):
        return label, None
    return label, bits


def feedback(row, raw, arm):
    if arm == "active":
        bits = parse_query(row, raw)[1]
    elif arm == "control":
        bits = row["control"]
    elif arm == "oracle":
        bits = row["optimal"][0]
    else:
        raise ValueError(arm)
    if bits is None:
        return "没有新增观测。"
    value = row["tables"][row["truth"]][int(bits, 2)]
    return f"追加实测：{bits} → {value}。"


def predict_prompt(row, raw, arm):
    return (
        row["setup"]
        + "\n"
        + feedback(row, raw, arm)
        + "\n"
        + row["transfer"]
        + "\n先写当前证据仍允许的全部规则字母（升序）。再写目标各记录的输出串："
        "若仍有分歧，对应位置写?。仅答 字母串;输出串。"
    )


def cost(row, bits):
    return sum(int(b) * w for b, w in zip(bits, row["weights"], strict=True))


def informative(row, bits):
    return bits is not None and len({row["tables"][h][int(bits, 2)] for h in row["possible"]}) > 1


def prediction(row, bits):
    hypotheses = row["truth"] if informative(row, bits) else row["possible"]
    answers = [row["targets"][h] for h in hypotheses]
    pattern = "".join(col[0] if len(set(col)) == 1 else "?" for col in zip(*answers, strict=True))
    return hypotheses, pattern


def metrics(row, outputs):
    key = row["key"]
    initial = outputs[key, "query"]
    compatible, bits = parse_query(row, initial)
    distinct = informative(row, bits)
    result = dict(
        initial_set=compatible == row["possible"],
        valid_query=bits is not None,
        separating_query=distinct,
        minimum_query=bits in row["optimal"],
        counterexample=distinct and row["truth"] != row["prior"],
    )
    if distinct:
        result["extra_cost"] = cost(row, bits) - row["min_cost"]
    for arm, test in zip(ARMS, (bits, row["control"], row["optimal"][0]), strict=True):
        pred = outputs[key, arm].strip().replace("；", ";").split(";")
        rule, ans = map(str.strip, pred) if len(pred) == 2 else ("", "")
        h, s = prediction(row, test)
        result[arm + "_update"] = rule == h
        result[arm + "_evidence_correct"] = (rule, ans) == (h, s)
        result[arm + "_transfer"] = ans == row["targets"][row["truth"]]
        result[arm + "_joint"] = (
            rule == row["truth"] and result[arm + "_transfer"] and informative(row, test)
        )
    result["end_to_end"] = result["initial_set"] and distinct and result["active_joint"]
    return result


def summarize(rows, outputs):
    groups = defaultdict(list)
    family = defaultdict(list)
    all_items = []
    for row in rows:
        m = metrics(row, outputs)
        groups[row["pair"]].append(m)
        family[row["family"]].append(m)
        all_items.append(m)
    if any(len(g) != 2 for g in groups.values()):
        raise ValueError("incomplete twin")

    def rates(items):
        return {k: mean(m[k] for m in items if k in m) for k in sorted(set().union(*items))}

    return dict(
        n=len(rows),
        overall=rates(all_items),
        families={k: rates(v) for k, v in family.items()},
        both_worlds=mean(all(m["end_to_end"] for m in g) for g in groups.values()),
        by_prior={
            label: rates(
                [
                    m
                    for r, m in zip(rows, all_items, strict=True)
                    if (r["truth"] == r["prior"]) == confirm
                ]
            )
            for label, confirm in [("confirmed", True), ("refuted", False)]
        },
    )
