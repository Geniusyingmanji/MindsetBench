import asyncio
from collections import Counter, defaultdict
from itertools import product

from mindsetbench import counterexamples as ce
from mindsetbench.runner.providers import MockProvider
from mindsetbench.runner.unified import dataset, first, plan, run, second, summarize


def test_worlds():
    rows = dataset("counterexamples")
    assert len(rows) == 100 and Counter(r["truth"] for r in rows) == dict.fromkeys("ABCD", 25)
    pairs = defaultdict(list)
    for row in rows:
        pairs[row["pair"]].append(row)
        h = "".join(
            sorted(
                label
                for label, t in row["tables"].items()
                if all(t[int(x, 2)] == v for x, v in row["observed"].items())
            )
        )
        assert len(h) == 2 and h == row["possible"]
        assert len(set(row["tables"].values())) == 4
        choices = []
        for b in product("01", repeat=6):
            s = "".join(b)
            if s in row["observed"] or s in row["target_inputs"]:
                continue
            outputs = {row["tables"][label][int(s, 2)] for label in h}
            if len(outputs) == 2:
                choices.append(
                    (sum(v for v, x in zip(row["weights"], b, strict=True) if x == "1"), s)
                )
        assert row["optimal"] == [s for c, s in choices if c == min(choices)[0]]
        assert ce.cost(row, row["control"]) == row["min_cost"] == min(choices)[0]
        assert not ce.informative(row, row["control"])
        for i, vector in enumerate(row["vectors"]):
            fields = dict(zip(row["columns"], vector, strict=True))
            raw = "".join(fields[f] for f in row["names"])
            assert raw == row["target_inputs"][i] and raw not in row["observed"]
            for label in h:
                assert row["targets"][label][i] == row["tables"][label][int(raw, 2)]
        for invalid in ["bad", "0000000", *row["observed"], *row["target_inputs"]]:
            assert ce.feedback(row, "AB;" + invalid, "active") == "没有新增观测。"
    assert len(pairs) == 50
    for a, b in pairs.values():
        assert ce.query_prompt(a) == ce.query_prompt(b)
        assert a["truth"] != b["truth"] and a["transfer"] == b["transfer"]
        assert ce.predict_prompt(a, "", "control") == ce.predict_prompt(b, "", "control")
        assert ce.predict_prompt(a, "", "oracle") != ce.predict_prompt(b, "", "oracle")
        assert (
            sum(
                x != y
                for x, y in zip(a["targets"][a["truth"]], b["targets"][b["truth"]], strict=True)
            )
            == 3
        )


def test_counterexample_scoring():
    rows = dataset("counterexamples")
    outputs = {}
    for r in rows:
        outputs[r["key"], "query"] = r["possible"] + ";" + r["optimal"][-1]
        for arm in ce.ARMS:
            bits = r["control"] if arm == "control" else r["optimal"][0]
            outputs[r["key"], arm] = ";".join(ce.prediction(r, bits))
    assert len(list(first("counterexamples", rows))) == 100
    assert len(second(rows, outputs, "counterexamples")) == 300
    metrics = summarize("counterexamples", rows, outputs)
    assert metrics["both_worlds"] == metrics["overall"]["minimum_query"] == 1
    assert metrics["overall"]["control_evidence_correct"] == 1
    assert metrics["overall"]["control_joint"] == 0
    for r in rows:
        outputs[r["key"], "active"] = r["prior"] + ";" + r["targets"][r["prior"]]
    biased = summarize("counterexamples", rows, outputs)
    assert biased["both_worlds"] == 0 and biased["overall"]["active_joint"] == 0.5


def test_counterexample_resume(tmp_path):
    assert plan(["counterexamples"], ["offline"], 1)["total"] == 400

    def execute(limit):
        return asyncio.run(
            run(
                tmp_path / "ce.sqlite",
                ["counterexamples"],
                ["offline"],
                MockProvider({}, default="?"),
                backend="mock",
                limit=limit,
            )
        )

    assert execute(113)["new_calls"] == 113
    report = execute(400)
    assert report["new_calls"] == 287 and report["complete"]
    assert report["results"][0]["metrics"]["overall"]["valid_query"] == 0
    assert execute(1)["new_calls"] == 0
