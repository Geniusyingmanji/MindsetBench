import asyncio
import json
import sqlite3
from pathlib import Path

import pytest

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.models.prompt import Condition
from mindsetbench.models.run import ModelResponse
from mindsetbench.open_review_packet import PUBLIC_TASK_FIELDS, build_review_packet
from mindsetbench.open_review_template import build_review_template
from mindsetbench.open_runner import OpenRunConfig, OpenStore, collect_open
from mindsetbench.open_tasks import DIMENSIONS, OpenReview, digest, load_open_suite


class FakeProvider:
    def __init__(self, finish="stop"):
        self.finish = finish
        self.calls = 0

    async def generate(self, request):
        self.calls += 1
        return ModelResponse(text="待核查的草案。", model="mock", finish_reason=self.finish)


@pytest.fixture
def experiment(tmp_path):
    suite = load_open_suite(PROJECT_ROOT / "data/open/depth-open-conceptual2.json")
    config = OpenRunConfig(
        experiment_id="packet-test", model="mock", endpoint="https://example.invalid",
        conditions=[Condition.TARGET_ONLY, Condition.WITH_SOURCE], samples_per_item=1,
        max_retries=0, concurrency=1,
    )
    store = OpenStore(tmp_path / "run.sqlite")
    try:
        yield suite, config, store
    finally:
        store.close()


def test_packet_contains_exact_frozen_public_dossier_and_no_private_fields(experiment):
    suite, config, store = experiment
    provider = FakeProvider()
    asyncio.run(collect_open(suite, config, provider, store))
    before = list(store.connection.iterdump())
    packet = build_review_packet(store.path, config.experiment_id)
    assert packet["complete_collection"] and packet["completed_episodes"] == 4
    assert packet["accuracy"] is None and packet["condition_labels_hidden"]
    assert packet["missing_episode_count"] == 0
    for public, original in zip(packet["tasks"], suite.tasks, strict=True):
        assert set(public) == set(PUBLIC_TASK_FIELDS)
        raw = original.model_dump(mode="json")
        assert public == {key: raw[key] for key in PUBLIC_TASK_FIELDS}
    for e in packet["episodes"]:
        assert not {"condition", "sample_index", "records", "provenance"}.intersection(e)
        assert e["correct"] is None
    rendered = json.dumps(packet, ensure_ascii=False)
    for task in suite.tasks:
        assert task.source.solution not in rendered and task.mindset not in rendered
        assert all(n not in rendered for n in task.reviewer_calibration.failure_examples)
    assert list(store.connection.iterdump()) == before and provider.calls == 8
    saved_hash = packet.pop("packet_sha256")
    assert digest(packet) == saved_hash


def test_packet_uses_snapshot_without_reading_current_task_files(experiment, monkeypatch):
    suite, config, store = experiment
    asyncio.run(collect_open(suite, config, FakeProvider(), store))
    def reject_file_read(*args, **kwargs):
        raise AssertionError("packet must not read current task files")

    monkeypatch.setattr(Path, "open", reject_file_read)
    packet = build_review_packet(store.path, config.experiment_id)
    assert len(packet["tasks"]) == 2 and packet["suite_sha256"] == digest(suite)


def test_incomplete_collection_is_explicit_and_raw_answers_are_retained(experiment):
    suite, config, store = experiment
    asyncio.run(collect_open(suite, config, FakeProvider(finish="length"), store))
    with pytest.raises(ValueError, match="incomplete"):
        build_review_packet(store.path, config.experiment_id)
    partial = build_review_packet(store.path, config.experiment_id, allow_partial=True)
    assert not partial["complete_collection"] and partial["completed_episodes"] == 0
    assert len(partial["episodes"]) == 4 and partial["saved_stage_responses"] == 4
    assert all(e["answers"]["initial"]["text"] == "待核查的草案。" for e in partial["episodes"])
    assert all(e["collection_status"] == "incomplete" for e in partial["episodes"])


def test_registered_empty_run_is_not_a_completed_packet(experiment):
    suite, config, store = experiment
    store.register(suite, config)
    partial = build_review_packet(store.path, config.experiment_id, allow_partial=True)
    assert partial["missing_episode_count"] == partial["planned_episodes"] == 4
    assert partial["episodes"] == [] and partial["accuracy"] is None


def test_corrupt_response_is_rejected_before_packet_creation(experiment):
    suite, config, store = experiment
    asyncio.run(collect_open(suite, config, FakeProvider(), store))
    rowid, raw = store.connection.execute(
        "SELECT rowid,record_json FROM open_stages LIMIT 1"
    ).fetchone()
    record = json.loads(raw)
    record["response"]["text"] = "tampered"
    store.connection.execute(
        "UPDATE open_stages SET record_json=? WHERE rowid=?", (json.dumps(record), rowid)
    )
    store.connection.commit()
    with pytest.raises(ValueError, match="hash mismatch"):
        build_review_packet(store.path, config.experiment_id)


def test_unknown_database_is_not_created(tmp_path):
    path = tmp_path / "missing.sqlite"
    with pytest.raises(sqlite3.OperationalError):
        build_review_packet(path, "unknown")
    assert not path.exists()


@pytest.mark.parametrize("field", ["system", "template_version"])
def test_snapshot_system_and_template_are_verified(experiment, field):
    suite, config, store = experiment
    asyncio.run(collect_open(suite, config, FakeProvider(), store))
    raw = store.connection.execute(
        "SELECT snapshot_json FROM open_experiments WHERE id=?", (config.experiment_id,)
    ).fetchone()[0]
    snapshot = json.loads(raw)
    snapshot[field] = "tampered"
    store.connection.execute(
        "UPDATE open_experiments SET snapshot_json=? WHERE id=?",
        (json.dumps(snapshot), config.experiment_id),
    )
    store.connection.commit()
    with pytest.raises(ValueError, match="system/template"):
        build_review_packet(store.path, config.experiment_id)


def test_blank_review_forms_bind_answers_but_do_not_assign_grades_or_identity(experiment):
    suite, config, store = experiment
    asyncio.run(collect_open(suite, config, FakeProvider(), store))
    forms = build_review_template(store.path, config.experiment_id)
    packet = build_review_packet(store.path, config.experiment_id)
    assert len(forms) == 4
    for form, episode in zip(forms, packet["episodes"], strict=True):
        assert form["episode_id"] == episode["episode_id"]
        assert form["suite_sha256"] == digest(suite)
        for stage in ("initial", "revision"):
            assert form[f"{stage}_sha256"] == episode["answers"][stage]["sha256"]
        assert form["reviewer_id"] is None and form["role"] is None
        assert form["condition_label_hidden"] is True
        assert [s["dimension"] for s in form["scores"]] == list(DIMENSIONS)
        assert all(s["score"] is None and s["rationale"] == "" for s in form["scores"])
        assert all(s["initial_quote"] == s["revision_quote"] == "" for s in form["scores"])
        with pytest.raises(ValueError):
            OpenReview.model_validate(form)


def test_review_form_export_is_read_only_and_does_not_leak_conditions(experiment):
    suite, config, store = experiment
    provider = FakeProvider()
    asyncio.run(collect_open(suite, config, provider, store))
    before = list(store.connection.iterdump())
    forms = build_review_template(store.path, config.experiment_id)
    assert list(store.connection.iterdump()) == before and provider.calls == 8
    for form in forms:
        assert set(form) == set(OpenReview.model_fields)
        assert not {"condition", "sample_index", "source", "provenance"}.intersection(form)


def test_review_form_mutation_does_not_fill_other_episodes(experiment):
    suite, config, store = experiment
    asyncio.run(collect_open(suite, config, FakeProvider(), store))
    forms = build_review_template(store.path, config.experiment_id)
    forms[0]["scores"][0]["score"] = 3
    forms[0]["contested_points"].append("局部争议")
    assert all(f["scores"][0]["score"] is None for f in forms[1:])
    assert all(f["contested_points"] == [] for f in forms[1:])


def test_review_form_rejects_incomplete_collection(experiment):
    suite, config, store = experiment
    asyncio.run(collect_open(suite, config, FakeProvider(finish="length"), store))
    with pytest.raises(ValueError, match="incomplete"):
        build_review_template(store.path, config.experiment_id)
