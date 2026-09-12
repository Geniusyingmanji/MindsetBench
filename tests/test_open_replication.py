import asyncio
import json
import sqlite3

import pytest

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.models.prompt import Condition
from mindsetbench.models.run import ModelResponse
from mindsetbench.open_replication import summarize_replication
from mindsetbench.open_runner import OpenRunConfig, OpenStore, collect_open
from mindsetbench.open_tasks import load_open_suite


class FakeProvider:
    def __init__(self, finish="stop", model="mock"):
        self.finish = finish
        self.model = model

    async def generate(self, request):
        return ModelResponse(text="完全相同的保留回答。", model=self.model,
                             finish_reason=self.finish,
                             raw_metadata={"negotiated_parameters": ["dropped-temperature"]})


@pytest.fixture
def make_cohort(tmp_path):
    stores = []

    def make(name, *, count=1, seed=1, finish="stop", collect=True, returned="mock",
             suite_file="depth-open-constitutive2.json", **changes):
        suite = load_open_suite(PROJECT_ROOT / "data/open" / suite_file)
        config = OpenRunConfig(
            experiment_id=name, model="mock", endpoint="https://example.invalid",
            conditions=[Condition.TARGET_ONLY, Condition.WITH_SOURCE], samples_per_item=count,
            seed=seed, max_retries=0, concurrency=1, **changes,
        )
        store = OpenStore(tmp_path / f"{name}.sqlite")
        stores.append(store)
        if collect:
            asyncio.run(collect_open(suite, config, FakeProvider(finish, returned), store))
        else:
            store.register(suite, config)
        return store, (store.path, config.experiment_id)

    yield make
    for store in stores:
        store.close()


def test_pool_is_read_only_counts_both_cohorts_and_preserves_duplicates(make_cohort):
    first, a = make_cohort("first", count=2, seed=1)
    second, b = make_cohort("second", count=3, seed=2)
    before = [list(s.connection.iterdump()) for s in (first, second)]
    report = summarize_replication([a, b])
    assert report["complete_collection"] and report["completed_episodes"] == 20
    assert report["saved_stage_responses"] == 40
    assert all(g["completed_episodes"] == 5 for g in report["groups"])
    assert all(g["unique_initial_texts"] == 1 for g in report["groups"])
    assert len(report["exact_duplicate_answers"]) == 8
    assert report["requested_seed_reuse"] == []
    assert report["accuracy"] is None and not report["independent_sample_claim"]
    assert report["effective_temperature"] is None and report["seed_honored"] is None
    assert before == [list(s.connection.iterdump()) for s in (first, second)]


def test_duplicate_cohort_and_missing_database_are_not_silently_accepted(make_cohort, tmp_path):
    _, a = make_cohort("first")
    with pytest.raises(ValueError, match="duplicate"):
        summarize_replication([a, a])
    missing = tmp_path / "missing.sqlite"
    with pytest.raises(sqlite3.OperationalError):
        summarize_replication([a, (missing, "missing")])
    assert not missing.exists()


def test_at_least_two_cohorts_are_required(make_cohort):
    _, a = make_cohort("first")
    for cohorts in ([], [a]):
        with pytest.raises(ValueError, match="at least two"):
            summarize_replication(cohorts)


def test_different_frozen_suite_is_rejected_even_without_answers(make_cohort):
    _, a = make_cohort("first", collect=False)
    _, b = make_cohort("second", collect=False, suite_file="depth-open-reflexive2.json")
    with pytest.raises(ValueError, match="incompatible"):
        summarize_replication([a, b], allow_partial=True)


def test_different_budget_is_not_pooled(make_cohort):
    _, a = make_cohort("first", max_output_tokens=8192)
    _, b = make_cohort("second", max_output_tokens=16384)
    with pytest.raises(ValueError, match="incompatible"):
        summarize_replication([a, b])


def test_returned_model_labels_must_match(make_cohort):
    _, a = make_cohort("first")
    _, b = make_cohort("second", returned="different-model")
    with pytest.raises(ValueError, match="returned model"):
        summarize_replication([a, b])


def test_partial_and_empty_cohorts_do_not_become_complete_samples(make_cohort):
    _, a = make_cohort("first")
    _, b = make_cohort("second", finish="length")
    _, c = make_cohort("third", collect=False)
    with pytest.raises(ValueError, match="incomplete"):
        summarize_replication([a, b, c])
    report = summarize_replication([a, b, c], allow_partial=True)
    assert report["planned_episodes"] == 12 and report["completed_episodes"] == 4
    assert report["saved_stage_responses"] == 12 and not report["complete_collection"]
    assert all(g["complete_initial_answers"] == 1 for g in report["groups"])


def test_same_seed_new_experiment_is_reported_not_removed(make_cohort):
    _, a = make_cohort("first", seed=10)
    _, b = make_cohort("second", seed=10)
    report = summarize_replication([a, b])
    assert report["completed_episodes"] == 8
    assert len(report["requested_seed_reuse"]) == 8
    assert all(len(item["occurrences"]) == 2 for item in report["requested_seed_reuse"])


def test_tampered_answer_and_template_are_rejected(make_cohort):
    _, a = make_cohort("first")
    store, b = make_cohort("second")
    raw = store.connection.execute('SELECT snapshot_json FROM open_experiments').fetchone()[0]
    snapshot = json.loads(raw)
    snapshot["system"] = "tampered"
    store.connection.execute('UPDATE open_experiments SET snapshot_json=?', (json.dumps(snapshot),))
    store.connection.commit()
    with pytest.raises(ValueError, match="system/template"):
        summarize_replication([a, b])
    store.connection.execute('UPDATE open_experiments SET snapshot_json=?', (raw,))
    rowid, raw_record = store.connection.execute(
        'SELECT rowid,record_json FROM open_stages LIMIT 1'
    ).fetchone()
    record = json.loads(raw_record)
    record["response"]["text"] = "changed"
    store.connection.execute('UPDATE open_stages SET record_json=? WHERE rowid=?',
                             (json.dumps(record), rowid))
    store.connection.commit()
    with pytest.raises(ValueError, match="hash mismatch"):
        summarize_replication([a, b])
