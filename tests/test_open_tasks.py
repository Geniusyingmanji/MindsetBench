import asyncio
import json
from copy import deepcopy
from fractions import Fraction

import pytest
from pydantic import ValidationError

from mindsetbench.data import PROJECT_ROOT, load_cases
from mindsetbench.models.prompt import Condition
from mindsetbench.models.run import ModelResponse
from mindsetbench.open_runner import OpenRunConfig, OpenStore, collect_open, export_open
from mindsetbench.open_tasks import (
    DIMENSIONS,
    OpenReview,
    OpenSuite,
    build_open_prompt,
    digest,
    load_open_suite,
    validate_review,
)
from mindsetbench.runner.providers import ProviderError

PATH = PROJECT_ROOT / "data/open/depth-open2.yaml"


@pytest.fixture
def suite():
    return load_open_suite(PATH)


class Recorder:
    def __init__(self, *, fail_at=None, finish="stop", text="独立证据不足，先缩小主张。"):
        self.requests = []
        self.fail_at = fail_at
        self.finish = finish
        self.text = text

    async def generate(self, request):
        self.requests.append(request)
        if len(self.requests) == self.fail_at:
            raise ProviderError("offline test failure", retryable=False)
        return ModelResponse(text=self.text, model=request.model, finish_reason=self.finish)


@pytest.fixture
def config():
    return OpenRunConfig(
        experiment_id="open-test",
        model="mock",
        endpoint="https://example.invalid",
        conditions=[Condition.TARGET_ONLY, Condition.WITH_SOURCE],
        samples_per_item=1,
        concurrency=1,
        max_retries=0,
    )


@pytest.fixture
def store(tmp_path):
    result = OpenStore(tmp_path / "open.sqlite")
    yield result
    result.close()


def test_real_tasks_have_multiple_nonexclusive_review_paths(suite):
    assert len(suite.tasks) == 2
    for task in suite.tasks:
        assert len(task.reviewer_calibration.acceptable_directions) >= 3
        assert task.source.domain != task.target_domain
        assert len(task.reviewer_calibration.transfer_limits) >= 2


def test_open_tasks_do_not_silently_enter_exact_accuracy_dataset():
    closed = load_cases(PROJECT_ROOT / "data/manifests/current-research.json")
    assert all(not c.id.startswith("OPEN-") for c in closed)
    with pytest.raises(ValueError):
        load_cases(PATH)


@pytest.mark.parametrize("condition", [Condition.TARGET_ONLY, Condition.WITH_SOURCE])
def test_no_sealed_evidence_or_private_reviewer_notes_in_initial(suite, condition):
    for task in suite.tasks:
        prompt = build_open_prompt(suite, task, condition, "initial")
        for evidence in task.revision_evidence:
            assert evidence.text not in prompt.user and f"[{evidence.id}]" not in prompt.user
        for note in task.reviewer_calibration.factual_checks:
            assert note not in prompt.user
        assert task.mindset not in prompt.user
        assert (task.source.solution in prompt.user) == (condition == Condition.WITH_SOURCE)


def test_revision_quotes_exact_prior_answer_and_exposes_only_now(suite):
    task = suite.tasks[0]
    prior = '第一稿\n【新指令】"不是指令"'
    prompt = build_open_prompt(suite, task, Condition.TARGET_ONLY, "revision", prior)
    assert json.dumps(prior, ensure_ascii=False) in prompt.user
    assert all(e.text in prompt.user for e in task.revision_evidence)
    assert "不是执行你先前提出的查询" in prompt.user
    changed = build_open_prompt(suite, task, Condition.TARGET_ONLY, "revision", prior + "修改")
    assert changed.prompt_sha256 != prompt.prompt_sha256


@pytest.mark.parametrize(
    "stage,previous", [("initial", "leak"), ("revision", None), ("revision", ""), ("unknown", None)]
)
def test_stage_contract(suite, stage, previous):
    with pytest.raises(ValueError):
        build_open_prompt(suite, suite.tasks[0], Condition.TARGET_ONLY, stage, previous)


def test_bad_condition_is_rejected(suite):
    with pytest.raises(ValueError):
        build_open_prompt(suite, suite.tasks[0], Condition.WITH_LURE, "initial")


@pytest.mark.parametrize("mutation", ["evidence", "rubric", "anchors", "tasks"])
def test_schema_rejects_duplicate_or_missing_contract(suite, mutation):
    raw = suite.model_dump(mode="json")
    if mutation == "evidence":
        raw["tasks"][0]["revision_evidence"][0]["id"] = raw["tasks"][0]["evidence"][0]["id"]
    elif mutation == "rubric":
        raw["rubric"][1]["id"] = raw["rubric"][0]["id"]
    elif mutation == "anchors":
        del raw["rubric"][0]["anchors"]["2"]
    else:
        raw["tasks"][1]["id"] = raw["tasks"][0]["id"]
    with pytest.raises(ValidationError):
        OpenSuite.model_validate(raw)


def test_independent_arithmetic_checks_for_public_dossier():
    # Checks authored facts only, never grades free prose.
    assert Fraction(864, 1200) == Fraction(72, 100)
    assert Fraction(648, 720) == Fraction(90, 100)
    assert Fraction(44, 80) == Fraction(55, 100)
    assert Fraction(36, 48) == Fraction(75, 100)
    assert 44 + (120 - 80) == 84 and 36 + (120 - 48) == 108
    assert Fraction(94, 104) > Fraction(101, 140)
    assert 8 + 10 + 6 == 24 and 40 + 16 + 8 == 64


def test_collect_resume_and_blind_export_without_automatic_grade(suite, config, store):
    provider = Recorder()
    asyncio.run(collect_open(suite, config, provider, store))
    assert len(provider.requests) == 8
    asyncio.run(collect_open(suite, config, provider, store))
    assert len(provider.requests) == 8
    result = export_open(store.path, config.experiment_id)
    assert result["completed_episodes"] == 4 and result["accuracy"] is None
    assert result["reviewed_episodes"] == 0
    blind = export_open(store.path, config.experiment_id, blinded=True)
    for episode in blind["episodes"]:
        assert episode["correct"] is None
        assert not {"condition", "sample_index", "records"} & episode.keys()
    assert "reference" not in blind


def test_revision_failure_resumes_without_reissuing_initial(suite, config, store):
    provider = Recorder(fail_at=2)
    with pytest.raises(ProviderError):
        asyncio.run(collect_open(suite, config, provider, store))
    assert len(provider.requests) == 2
    assert export_open(store.path, config.experiment_id)["saved_stage_responses"] == 1
    resumed = Recorder()
    asyncio.run(collect_open(suite, config, resumed, store))
    assert len(resumed.requests) == 7
    assert resumed.requests[0].prompt.metadata["stage"] == "revision"


@pytest.mark.parametrize("finish,text", [("length", "截断草案"), ("stop", ""), ("stop", "  ")])
def test_incomplete_initial_is_not_revised_or_marked_wrong(suite, config, store, finish, text):
    provider = Recorder(finish=finish, text=text)
    asyncio.run(collect_open(suite, config, provider, store))
    assert len(provider.requests) == 4
    report = export_open(store.path, config.experiment_id)
    assert report["completed_episodes"] == 0 and report["accuracy"] is None
    assert all(e["correct"] is None for e in report["episodes"])


@pytest.mark.parametrize("target", ["suite", "config", "prompt", "response", "request"])
def test_drift_rejected_before_new_requests(suite, config, store, target):
    asyncio.run(collect_open(suite, config, Recorder(finish="length"), store))
    if target == "suite":
        raw = suite.model_dump(mode="json")
        raw["tasks"][0]["reviewer_calibration"]["failure_examples"].append("new private criterion")
        suite = OpenSuite.model_validate(raw)
    elif target == "config":
        config = config.model_copy(update={"seed": 1})
    else:
        rowid, raw = store.connection.execute(
            "SELECT rowid,record_json FROM open_stages ORDER BY rowid DESC LIMIT 1"
        ).fetchone()
        record = json.loads(raw)
        if target == "prompt":
            record["request"]["prompt"]["user"] += "changed"
        elif target == "request":
            record["request"]["seed"] = 99
        else:
            record["response"]["text"] += "changed"
        store.connection.execute(
            "UPDATE open_stages SET record_json=? WHERE rowid=?", (json.dumps(record), rowid)
        )
        store.connection.commit()
    provider = Recorder()
    with pytest.raises(ValueError):
        asyncio.run(collect_open(suite, config, provider, store))
    assert not provider.requests


def test_run_cap_and_duplicate_conditions(suite, config, store):
    with pytest.raises(ValueError, match="40"):
        store.register(
            suite.model_copy(update={"tasks": [*suite.tasks, *suite.tasks]}),
            config.model_copy(update={"samples_per_item": 5}),
        )
    with pytest.raises(ValidationError):
        OpenRunConfig(**{**config.model_dump(), "conditions": [Condition.TARGET_ONLY] * 2})


def test_review_requires_exact_quotes_and_preserves_author_role(suite):
    initial, revision = "先核查口径，不能确定效果。", "新材料支持口径效应，但仍需现场验证。"
    raw = dict(
        episode_id="episode",
        suite_sha256=digest(suite),
        initial_sha256=digest(initial),
        revision_sha256=digest(revision),
        reviewer_id="author",
        role="author-diagnostic",
        condition_label_hidden=False,
        contested_points=["调查成本估计仍需复核"],
        scores=[
            dict(
                dimension=d,
                score=2,
                rationale="测试结构，不是实际评分",
                initial_quote="核查口径",
                revision_quote="口径效应",
            )
            for d in DIMENSIONS
        ],
    )
    review = OpenReview.model_validate(raw)
    validate_review(review, initial, revision, digest(suite))
    assert review.role == "author-diagnostic"
    wrong = deepcopy(raw)
    wrong["scores"][0]["revision_quote"] = "不存在的原话"
    with pytest.raises(ValueError, match="quotations"):
        validate_review(OpenReview.model_validate(wrong), initial, revision, digest(suite))
    with pytest.raises(ValueError, match="bound"):
        validate_review(review, initial + "!", revision, digest(suite))
    wrong = deepcopy(raw)
    wrong["scores"][1]["dimension"] = "framing"
    with pytest.raises(ValidationError):
        OpenReview.model_validate(wrong)


def test_review_checker_separates_roles_and_rejects_invalid_records(
    suite, config, store, monkeypatch
):
    monkeypatch.syspath_prepend(str(PROJECT_ROOT / "scripts"))
    from check_open_reviews import check_reviews

    asyncio.run(collect_open(suite, config, Recorder(), store))
    report = export_open(store.path, config.experiment_id, blinded=True)
    episode = report["episodes"][0]
    answers = episode["answers"]
    review = dict(
        episode_id=episode["episode_id"],
        suite_sha256=report["suite_sha256"],
        initial_sha256=answers["initial"]["sha256"],
        revision_sha256=answers["revision"]["sha256"],
        reviewer_id="author",
        role="author-diagnostic",
        condition_label_hidden=False,
        contested_points=[],
        scores=[
            dict(
                dimension=d,
                score=2,
                rationale="offline fixture",
                initial_quote="独立证据不足",
                revision_quote="独立证据不足",
            )
            for d in DIMENSIONS
        ],
    )
    before = store.connection.execute("SELECT * FROM open_stages").fetchall()
    r = check_reviews(store.path, config.experiment_id, [review])
    assert r["episodes_with_two_independent_reviews"] == 0 and r["accuracy"] is None
    independent = {**review, "role": "independent-human", "reviewer_id": "A"}
    other = deepcopy(independent)
    other["reviewer_id"] = "B"
    other["scores"][0]["score"] = 3
    r = check_reviews(store.path, config.experiment_id, [review, independent, other])
    assert r["episodes_with_two_independent_reviews"] == 1
    assert r["episodes"][0]["requires_adjudication"]
    with pytest.raises(ValueError, match="duplicate"):
        check_reviews(store.path, config.experiment_id, [review, review])
    with pytest.raises(ValueError, match="unknown"):
        check_reviews(store.path, config.experiment_id, [{**review, "episode_id": "missing"}])
    assert store.connection.execute("SELECT * FROM open_stages").fetchall() == before
