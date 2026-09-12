import importlib.util
import json
import sqlite3

import pytest

from mindsetbench.data import PROJECT_ROOT, load_cases
from mindsetbench.grading import grade_response
from mindsetbench.models.prompt import Condition
from mindsetbench.models.run import ModelResponse, TrialRecord
from mindsetbench.prompting import build_prompt
from mindsetbench.runner import ExperimentConfig, ResultStore
from mindsetbench.verification.performative_worlds import reference

DATASET = PROJECT_ROOT / "data/manifests/depth-performative2.json"


@pytest.fixture
def audit_module(monkeypatch):
    monkeypatch.syspath_prepend(str(PROJECT_ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "audit_run", PROJECT_ROOT / "scripts/audit_performative_run.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def database(tmp_path, audit_module, request):
    from run_depth_calibration import snapshot_dataset

    cases = load_cases(DATASET)
    path = tmp_path / "audit.sqlite"
    condition = getattr(request, "param", Condition.TARGET_ONLY)
    config = ExperimentConfig(experiment_id="audit-test", model="mock", conditions=[condition])
    snapshot_dataset(path, config.experiment_id, cases)
    with ResultStore(path) as store:
        store.register_experiment(config)
        for case, variant in zip(cases, ("base", "frontier"), strict=True):
            value = reference(variant)
            if variant == "base":
                value["worst_cost"] = 10  # Correct policy, false cost certificate.
            response = ModelResponse(
                text="ANSWER: " + json.dumps(value), model="mock", finish_reason="stop"
            )
            record = TrialRecord(
                experiment_id=config.experiment_id,
                case_id=case.id,
                schema_id=case.schema_id,
                level=case.level,
                paradigm=case.paradigm,
                model="mock",
                condition=condition,
                sample_index=0,
                seed=0,
                prompt=build_prompt(case.prompt_view(), condition),
                response=response,
                grade=grade_response(case.gold_view(), response.text),
            )
            store.save_trial(record)
    return path


def rows(path):
    with sqlite3.connect(path) as conn:
        return conn.execute("SELECT record_json FROM trials ORDER BY case_id").fetchall()


def test_independent_audit_preserves_scores_and_exposes_counterexample(audit_module, database):
    before = rows(database)
    report = audit_module.audit(database, "audit-test", DATASET)
    assert rows(database) == before
    assert report["integrity_check"]["changed_trials"] == []
    assert report["independent_audit"]["optimal_costs"] == {"base": 12, "frontier": 11}
    base, frontier = report["trials"]
    assert not base["correct"] and frontier["correct"]
    trace = base["independent_policy_audit"]
    assert trace["category"] == "misreported-cost-only"
    assert trace["claimed_worst_cost"] == 10 and trace["actual_worst_cost"] == 12
    assert trace["worst_execution"]["probe_cost"] == 0
    final = trace["worst_execution"]["final_action"]
    assert final["subsidy_cost"] + sum(final["absence_losses"].values()) == 12
    assert frontier["independent_policy_audit"]["category"] == "optimal-and-truthful"


def test_audit_refuses_stored_grade_drift(audit_module, database):
    with sqlite3.connect(database) as conn:
        record = json.loads(conn.execute("SELECT record_json FROM trials LIMIT 1").fetchone()[0])
        record["grade"]["artifact_metrics"]["worst_cost"] = -1
        conn.execute(
            "UPDATE trials SET record_json=? WHERE case_id=?",
            (json.dumps(record), record["case_id"]),
        )
    with pytest.raises(ValueError, match="grader drift"):
        audit_module.audit(database, "audit-test", DATASET)


@pytest.mark.parametrize("variant", ["base", "frontier"])
def test_oracle_and_witness_trace_consistency(audit_module, variant):
    value = reference(variant)
    traces = [
        audit_module.replay(value["policy"], rule, variant) for rule in audit_module.population()
    ]
    assert len(traces) == 30
    assert max(x["total_cost"] for x in traces) == audit_module.independent_optimum(variant)
    for trace in traces:
        assert trace["total_cost"] == trace["probe_cost"] + trace["final_action"]["terminal_cost"]
        assert trace["probe_cost"] == len(trace["probe_steps"])
        assert all(x["reset_applied"] == (variant == "base") for x in trace["probe_steps"])


def test_audit_rejects_other_protocol(audit_module, database):
    with pytest.raises(ValueError, match="only verified performative"):
        audit_module.audit(
            database, "audit-test", PROJECT_ROOT / "data/manifests/depth-archive2.json"
        )


def test_audit_does_not_repair_invalid_answers(audit_module, database):
    from mindsetbench.models.run import TrialRecord

    with ResultStore(database) as store:
        old = store.load_trials("audit-test")[0]
        broken = TrialRecord.model_validate(old.model_dump())
        broken.sample_index = 1
        broken.response.text = "ANSWER: not-json"
        broken.grade = grade_response(load_cases(DATASET)[0].gold_view(), broken.response.text)
        store.save_trial(broken)
    report = audit_module.audit(database, "audit-test", DATASET)
    bad = next(t for t in report["trials"] if t["sample_index"] == 1)
    assert not bad["correct"] and bad["failure_category"] == "format-or-contract"
    assert bad["independent_policy_audit"]["status"] == "not-replayed-invalid-or-missing-policy"


@pytest.mark.parametrize(
    "database",
    [
        Condition.H3_ORACLE_MINDSET,
        Condition.H3_FALSE_MINDSET,
    ],
    indirect=True,
)
def test_frozen_h3_hints_have_exact_replay_context(audit_module, database):
    report = audit_module.audit(database, "audit-test", DATASET)
    assert report["integrity_check"]["exact_prompts_verified"]
    assert report["integrity_check"]["changed_trials"] == []
    assert len(report["trials"]) == 2
    for trial in report["trials"]:
        assert trial["condition"] in ("h3-oracle-mindset", "h3-false-mindset")
    with ResultStore(database) as store:
        for record, case in zip(store.load_trials("audit-test"), load_cases(DATASET), strict=True):
            assert "[Insight]" in record.prompt.user
            assert case.target.answer.legacy_value() not in record.prompt.user
            assert "30 组" not in record.prompt.user and "最坏成本11" not in record.prompt.user
