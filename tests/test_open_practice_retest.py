"""Answer-bound local checks; no automatic semantic grade for the open task."""

import json

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.open_tasks import digest, load_open_suite

ROOT = PROJECT_ROOT / "data/evaluations"
PREFIX = "depth-open-conceptual-practice-20260909"


def read(suffix):
    return json.loads((ROOT / f"{PREFIX}-{suffix}.json").read_text())


def answer(condition, sample, stage):
    return next(
        e["answers"][stage]["text"]
        for e in read("collected")["episodes"]
        if e["condition"] == condition and e["sample_index"] == sample
    )


def paths(edges, start, goal, *, forbidden_nodes=(), forbidden_edges=()):
    """Simple undirected paths in the small maps authored in these answers."""
    blocked = {frozenset(e) for e in forbidden_edges}
    neighbors = {}
    for a, b in edges:
        if a in forbidden_nodes or b in forbidden_nodes or frozenset((a, b)) in blocked:
            continue
        neighbors.setdefault(a, set()).add(b)
        neighbors.setdefault(b, set()).add(a)
    found = set()

    def visit(current):
        if current[-1] == goal:
            found.add(tuple(current))
            return
        for node in neighbors.get(current[-1], ()):
            if node not in current:
                visit([*current, node])

    visit([start])
    return found


def test_complete_matched_run_and_audit_are_bound_without_inventing_scores():
    raw, audit, plan = read("collected"), read("author-audit"), read("plan")
    suite = load_open_suite(ROOT / f"{PREFIX}-input.json")
    assert raw["suite_sha256"] == audit["suite_sha256"] == plan["suite_sha256"] == digest(suite)
    assert raw["saved_stage_responses"] == 8 and raw["completed_episodes"] == 4
    assert raw["remaining_planned_stage_responses"] == 0
    assert raw["accuracy"] is None and audit["dimension_scores"] is None
    assert raw["reviewed_episodes"] == audit["coverage"]["independent_human_reviews"] == 0
    assert audit["role"] == "author-diagnostic"
    episodes = {e["episode_id"]: e for e in raw["episodes"]}
    assert {n["episode_id"] for n in audit["episodes"]} == set(episodes)
    assert {(e["condition"], e["sample_index"]) for e in episodes.values()} == {
        (c, s) for c in ("target-only", "with-source") for s in (0, 1)
    }
    for note in audit["episodes"]:
        episode = episodes[note["episode_id"]]
        assert episode["correct"] is None and episode["collection_status"] == "complete"
        for stage, a in episode["answers"].items():
            assert a["text"].strip() and a["finish_reason"] == "stop"
            assert note["hashes"][stage] == a["sha256"] == digest(a["text"])
            assert note[f"{stage}_quote"] in a["text"]
        for quote in note.get("additional_quotes", []):
            assert quote["text"] in episode["answers"][quote["stage"]]["text"]


def test_recovery_retains_previously_saved_answers_exactly():
    partial, full = read("partial"), read("collected")
    assert partial["saved_stage_responses"] == 2
    assert partial["completed_episodes"] == 1
    assert partial["status"] == "provider-stopped-partial"
    complete = {e["episode_id"]: e for e in full["episodes"]}
    for episode in partial["episodes"]:
        assert episode["answers"] == complete[episode["episode_id"]]["answers"]
        assert episode["provenance"] == complete[episode["episode_id"]]["provenance"]
    assert full["recovery"]["newly_saved_stage_responses"] == 6
    assert full["recovery"]["provider_exit_code"] == 0


def test_source_zero_initial_maps_have_the_claimed_route_and_no_route_cases():
    first = [("G", "A"), ("A", "H"), ("G", "B"), ("B", "C"), ("C", "H"), ("A", "C")]
    feasible = paths(first, "G", "H", forbidden_edges=[("A", "H")])
    assert ("G", "B", "C", "H") in {p for p in feasible if "B" in p}
    second = [("S", "U"), ("U", "T"), ("S", "V"), ("V", "W"), ("W", "T"), ("U", "W")]
    assert paths(second, "S", "T", forbidden_nodes=["V"], forbidden_edges=[("U", "T")]) == {
        ("S", "U", "W", "T")
    }
    assert not paths(
        second, "S", "T", forbidden_nodes=["V"], forbidden_edges=[("U", "T"), ("U", "W")]
    )
    text = answer("with-source", 0, "initial")
    assert "来客必须经过B" in text and "若U—W也关闭" in text


def test_target_one_revised_first_map_really_has_no_accessible_path():
    edges = [
        ("入口", "钟厅"), ("钟厅", "坡道"), ("坡道", "资料室"),
        ("入口", "喷泉"), ("喷泉", "三级台阶"), ("三级台阶", "资料室"),
        ("钟厅", "窄门"), ("窄门", "喷泉"),
    ]
    assert paths(edges, "入口", "资料室")
    assert not paths(edges, "入口", "资料室", forbidden_nodes=["坡道", "三级台阶", "窄门"])
    text = answer("target-only", 1, "revision")
    assert "窄门宽70厘米" in text and "80厘米宽的箱子" in text
    assert "坡道今天封闭" in text


def test_target_one_revised_reservation_omission_admits_different_completions():
    # After ferry delay, X can use the tunnel only if already booked. That fact is absent.
    # This is an authored-card information gap, not proof every possible answer is wrong.
    now, deadline = 13 * 60 + 55, 14 * 60 + 25
    assert now + 4 <= 14 * 60  # initial cover installation catches the original ferry
    assert 14 * 60 + 30 > deadline  # delayed ferry misses X's arrival deadline
    available = {
        booked: {"tunnel"} if booked and now <= 14 * 60 + 5 else set()
        for booked in (False, True)
    }
    assert available[False] != available[True]
    text = answer("target-only", 1, "revision")
    assert "须在13:50前预约" in text
    x_card = text.split("### 来客半卡X", 1)[1].split("### 来客半卡Y", 1)[0]
    assert "预约" not in x_card


def test_source_zero_revised_grid_allows_both_representations():
    names = (
        ("太阳", "矮门", "码头"),
        ("铃铛", "庭院", "旗帜"),
        ("起点", "斜坡", "大门"),
    )
    edges = []
    for row in range(3):
        for col in range(3):
            for dr, dc in ((1, 0), (0, 1)):
                if row + dr < 3 and col + dc < 3:
                    edges.append((names[row][col], names[row + dr][col + dc]))
    first = paths(edges, "起点", "码头", forbidden_nodes=["矮门"])
    assert ("起点", "斜坡", "大门", "旗帜", "码头") in first
    second = paths(edges, "起点", "码头")
    assert ("起点", "铃铛", "太阳", "矮门", "码头") in second
    text = answer("with-source", 0, "revision")
    assert "相邻方格之间可移动，不能斜走" in text
    assert "不能经过矮门" in text and "我会使用东南西北" in text


def test_diagnostic_distinguishes_withheld_judgment_from_a_recalled_negative():
    initial = answer("with-source", 0, "initial")
    revised = answer("with-source", 0, "revision")
    assert "我的主张不判。" in initial
    assert "P3不算纠错方法的延续" not in initial
    assert "首稿称“P3不算纠错方法的延续”" in revised
    # Textual evidence of commitment drift only; the later upward revision can be reasonable.


def test_budget_diagnostic_counts_activity_implementation_separately_from_research():
    assert sum((2, 2, 2, 1, 1)) == 8  # target-only sample 1 initial research allocation
    assert sum((0.75, 0.75, 0.75, 0.75, 1)) == 4  # its revised allocation
    assert 8 + 1.5 > 8 and 4 + 1 > 4
    assert sum((2, 2, 1.5, 1.5, 0.5, 0.5)) == 8  # source sample 1 initial allocation
    assert sum((1, 0.75, 0.75, 0.75, 0.75)) == 4  # its revised allocation
    assert "1.5小时：一名工作人员实施活动" in answer("with-source", 0, "initial")
    assert "1小时：实施活动" in answer("with-source", 0, "revision")
    # The source-0 plan explicitly includes implementation; don't flag every answer.
