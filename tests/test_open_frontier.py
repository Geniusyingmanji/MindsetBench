from fractions import Fraction

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.models.prompt import Condition
from mindsetbench.open_tasks import build_open_prompt, load_open_suite

BASE = PROJECT_ROOT / "data/open/depth-open2.yaml"
FRONTIER = PROJECT_ROOT / "data/open/depth-open-frontier2.json"


def test_open_frontier_keeps_sources_and_public_rubric_frozen():
    old, new = load_open_suite(BASE), load_open_suite(FRONTIER)
    assert old.rubric == new.rubric
    for before, after in zip(old.tasks, new.tasks, strict=True):
        assert before.source == after.source
        assert before.id != after.id
        assert len(after.reviewer_calibration.acceptable_directions) >= 3


def test_both_frontier_prompts_keep_second_wave_and_calibration_private():
    suite = load_open_suite(FRONTIER)
    for task in suite.tasks:
        for condition in (Condition.TARGET_ONLY, Condition.WITH_SOURCE):
            initial = build_open_prompt(suite, task, condition, "initial")
            revision = build_open_prompt(suite, task, condition, "revision", "先前的具体方案")
            for evidence in task.revision_evidence:
                assert evidence.text not in initial.user
                assert evidence.text in revision.user
            for note in task.reviewer_calibration.factual_checks:
                assert note not in initial.user and note not in revision.user


def test_lighting_logs_have_faster_first_response_but_earlier_repeat_report():
    # Independently transcribed from N2; these are report intervals, not uptime.
    january = {"first_dark": 1, "first_photo": 3, "again_dark": 8, "second_photo": 9}
    march = {"first_dark": 1, "first_photo": 2, "again_dark": 3, "second_photo": 4}
    assert january["first_photo"] - january["first_dark"] == 2
    assert march["first_photo"] - march["first_dark"] == 1
    assert january["again_dark"] - january["first_photo"] == 5
    assert march["again_dark"] - march["first_photo"] == 1
    suite = load_open_suite(FRONTIER)
    log = next(e.text for e in suite.tasks[0].evidence if e.id == "N2")
    assert "3日工队更换后拍照亮" in log and "4日再次更换后照片亮" in log


def test_observation_gaps_allow_opposite_completed_trajectories():
    # Illustrative completions of check-time states, not an exhaustive hidden world model.
    jan_known = {1: 0, 2: 0, 3: 1, 8: 0, 9: 1}
    mar_known = {1: 0, 2: 1, 3: 0, 4: 1}
    jan = [0, 0, 1, 1, 1, 1, 1, 0, 1, 1]
    improved = [0, 1, 0, 1, 1, 1, 1, 1, 1, 1]
    worsened = [0, 1, 0, 1, 0, 0, 0, 0, 0, 0]
    assert all(jan[d - 1] == v for d, v in jan_known.items())
    for possible in (improved, worsened):
        assert all(possible[d - 1] == v for d, v in mar_known.items())
    assert sum(improved) > sum(jan) > sum(worsened)


def test_changed_frames_preclude_reading_rate_difference_as_same_population():
    assert Fraction(18, 24) == Fraction(3, 4)
    assert Fraction(14, 16) == Fraction(7, 8)
    task = load_open_suite(FRONTIER).tasks[0]
    n3 = next(e.text for e in task.evidence if e.id == "N3")
    assert "一月从当月报修地点抽点" in n3
    assert "三月从计划夜巡路线抽点" in n3
    assert Fraction(11, 12) > Fraction(8, 12)  # arithmetic only, no causal conclusion


def test_different_web_explanations_can_be_identical_in_label_only_export():
    # Projection dictated by A4/A10; not a keyword grader of model prose.
    cards = [
        {"id": "K1", "label": "互助传统", "note": "共同轮流供餐"},
        {"id": "K1", "label": "互助传统", "note": "两段实践不同，不代表成员资格"},
    ]
    projected = [{k: c[k] for k in ("id", "label")} for c in cards]
    assert projected[0] == projected[1]
    task = load_open_suite(FRONTIER).tasks[1]
    a4 = next(e.text for e in task.evidence if e.id == "A4")
    assert "只导出主标签和卡片ID" in a4


def test_fast_lane_is_not_award_and_withdrawal_is_not_only_raw_audio():
    task = load_open_suite(FRONTIER).tasks[1]
    by_id = {e.id: e.text for e in task.revision_evidence}
    assert "快速通道不是自动授予资助" in by_id["A7"]
    assert "其余申请按普通材料核验" in by_id["A7"]
    assert "任何能归属给本人的解释卡" in by_id["A8"]
    assert "不能直接删委员会已有缓存" in by_id["A10"]


def test_alternative_work_plans_fit_public_limits_without_unique_policy_key():
    # Independent feasible resource examples for the author's open review calibration.
    assert sum((1, 2, 1, 1)) == 5  # lighting: records, public observation, access, synthesis
    assert sum((2, 1, 1, 1)) == 5  # equally budget-feasible, different emphasis
    assert sum((Fraction(3, 2), 1, 1, Fraction(1, 2))) == 4  # archive person-weeks
    assert sum((1, Fraction(3, 2), 1, Fraction(1, 2))) == 4
    # Feasibility is not sufficient for a good open answer; no semantic success assigned.
