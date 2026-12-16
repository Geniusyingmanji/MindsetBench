import json
from collections import Counter
from pathlib import Path

import pytest

from mindsetbench.runner.unified import first, summarize


def test_intervention(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from build_composition import build
    from check_composition import audit

    rows = list(map(json.loads, build(17)["keys.jsonl"].splitlines()))
    assert len({r["answer"] for r in rows}) == len({r["problem"] for r in rows}) == 120
    assert sorted(Counter((r["family"], r["reverse"]) for r in rows).values()) == [5] * 24
    jobs = list(first("composition", rows))
    texts = {(j["id"], j["condition"]): j["text"] for j in jobs}
    assert len(texts) == 480
    outputs = {}
    for row in rows:
        key = row["key"]
        a, b = [s["solution"] for s in row["sources"]]
        for arm in ("alone", "A", "B", "AB"):
            text = texts[key, arm]
            assert text.endswith(row["problem"]) and row["answer"] not in text
            assert (a in text) == ("A" in arm) and (b in text) == ("B" in arm)
        assert (texts[key, "AB"].index(b) < texts[key, "AB"].index(a)) == bool(row["reverse"])
        outputs[key, "AB"] = row["answer"]
        outputs[key, "A"] = row["probes"][1]["representative"] + ";0;0"
        outputs[key, "B"] = row["probes"][0]["representative"] + ";0;0"
        outputs[key, "alone"] = row["answer"].split(";")[0]
    result = summarize("composition", rows, outputs)["overall"]
    assert result["interaction"] == 1 and result["only_joint_correct"] == 120
    assert result["A"]["omit_B"] == result["B"]["omit_A"] == 1
    assert result["alone"]["action"] == 1 and not result["alone"]["accuracy"]
    with pytest.raises(ValueError):
        audit(dict(rows[0], answer="invalid"))
    with pytest.raises(ValueError):
        audit(dict(rows[0], probes=[]))
