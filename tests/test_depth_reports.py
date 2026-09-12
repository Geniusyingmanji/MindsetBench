import importlib.util
import json
import sqlite3

import pytest

from mindsetbench.data import PROJECT_ROOT, load_cases
from mindsetbench.models.prompt import Condition
from mindsetbench.models.run import GradeResult, ModelResponse, TrialRecord
from mindsetbench.prompting import build_prompt
from mindsetbench.runner import ExperimentConfig, ResultStore
from mindsetbench.verification.archive_worlds import archive_reference

DATASET = PROJECT_ROOT / "data/manifests/depth-archive2.json"
NOTE = "archive-group-title-typography-v1.1: balanced title delimiters preserve identity"


def script(name):
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / f"scripts/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def database(tmp_path):
    cases = load_cases(DATASET)
    case = cases[0]
    path = tmp_path / "regrade.sqlite"
    config = ExperimentConfig(
        experiment_id="regrade-test", model="mock", conditions=[Condition.WITH_SOURCE]
    )
    value = archive_reference("base")
    value["withdraw"] = [f"《{name}》" for name in value["withdraw"]]
    answer = json.dumps(value, ensure_ascii=False)
    record = TrialRecord(
        experiment_id=config.experiment_id,
        case_id=case.id,
        schema_id=case.schema_id,
        level=case.level,
        paradigm=case.paradigm,
        model="mock",
        condition=Condition.WITH_SOURCE,
        sample_index=0,
        seed=0,
        prompt=build_prompt(case.prompt_view(), Condition.WITH_SOURCE),
        response=ModelResponse(text="ANSWER: " + answer, model="mock", finish_reason="stop"),
        grade=GradeResult(
            correct=False,
            extracted=answer,
            parse_error="invalid-artifact-contract: invalid or duplicated provenance group",
        ),
    )
    script("run_depth_calibration").snapshot_dataset(path, config.experiment_id, cases)
    with ResultStore(path) as store:
        store.register_experiment(config)
        store.save_trial(record)
    return path


def raw_rows(path):
    with sqlite3.connect(path) as conn:
        return conn.execute("SELECT correct, record_json FROM trials").fetchall()


def test_readonly_regrade_keeps_original_trial_and_reports_both_grades(database):
    summarize = script("summarize_depth_calibration").summarize
    before = raw_rows(database)
    original = summarize(database, "regrade-test")
    assert original["groups"][0]["correct"] == 0
    assert original["groups"][0]["copy_probe_matches"] == 0
    assert original["groups"][0]["lure_answer_matches"] == 0
    assert not original["trials"][0]["matched_copy_probe"]
    assert "regrade" not in original
    revised = summarize(database, "regrade-test", regrade_dataset=DATASET, regrade_note=NOTE)
    assert revised["groups"][0]["correct"] == 1
    trial = revised["trials"][0]
    assert not trial["stored_grade"]["correct"]
    assert trial["regraded_grade"]["correct"] and trial["correct"]
    audit = revised["regrade"]
    assert audit["full_frozen_dataset_verified"] and audit["exact_prompts_verified"]
    assert audit["all_saved_trials_regraded"] == 1
    assert len(audit["changed_trials"]) == 1
    assert audit["revision_note"] == NOTE
    assert not audit["original_database_modified"]
    assert raw_rows(database) == before


@pytest.mark.parametrize(
    "kwargs",
    [
        {"regrade_dataset": DATASET},
        {"regrade_note": NOTE},
        {"regrade_dataset": DATASET, "regrade_note": " "},
    ],
)
def test_regrade_requires_explicit_dataset_and_reason(database, kwargs):
    with pytest.raises(ValueError):
        script("summarize_depth_calibration").summarize(database, "regrade-test", **kwargs)


def test_regrade_rejects_changed_dataset_including_hidden_gold(database):
    with sqlite3.connect(database) as conn:
        conn.execute("UPDATE dataset_snapshots SET cases_json='[]'")
    with pytest.raises(ValueError, match="immutable experiment snapshot"):
        script("summarize_depth_calibration").summarize(
            database, "regrade-test", regrade_dataset=DATASET, regrade_note=NOTE
        )


def test_regrade_rejects_legacy_database_without_snapshot(database):
    with sqlite3.connect(database) as conn:
        conn.execute("DROP TABLE dataset_snapshots")
    with pytest.raises(ValueError, match="preregistered dataset snapshot"):
        script("summarize_depth_calibration").summarize(
            database, "regrade-test", regrade_dataset=DATASET, regrade_note=NOTE
        )


@pytest.mark.parametrize("mutation", ["prompt", "condition"])
def test_regrade_refuses_prompt_drift_and_unreplayable_context(database, mutation):
    with sqlite3.connect(database) as conn:
        record = json.loads(conn.execute("SELECT record_json FROM trials").fetchone()[0])
        if mutation == "prompt":
            record["prompt"]["user"] += " injected drift"
            message = "saved prompt"
        else:
            record["condition"] = "random-source"
            message = "replay context"
        conn.execute("UPDATE trials SET record_json=?", (json.dumps(record),))
    with pytest.raises(ValueError, match=message):
        script("summarize_depth_calibration").summarize(
            database, "regrade-test", regrade_dataset=DATASET, regrade_note=NOTE
        )
