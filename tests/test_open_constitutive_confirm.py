"""Pre-registered repeat cohort: immutable prompts, disjoint requests, no fake scores."""

import json
from collections import Counter

from mindsetbench.data import PROJECT_ROOT
from mindsetbench.open_tasks import digest, load_open_suite

PLAN = PROJECT_ROOT / "data/evaluations/depth-open-constitutive-confirm-20260909-plan.json"


def read_plan():
    return json.loads(PLAN.read_text())


def test_repeat_is_same_suite_and_equal_conditions_with_new_cohort():
    plan = read_plan()
    old = json.loads((PROJECT_ROOT / plan["replication"]["original_plan"]).read_text())
    suite = load_open_suite(PROJECT_ROOT / plan["suite"])
    assert plan["suite_sha256"] == old["suite_sha256"] == digest(suite)
    assert plan["model"] == old["model"] == "gpt-5.6-sol"
    assert plan["max_output_tokens_per_stage"] == old["max_output_tokens_per_stage"] == 16384
    assert plan["conditions"] == old["conditions"] == ["target-only", "with-source"]
    for key in ("concurrency", "max_retries", "request_timeout_seconds"):
        assert plan[key] == old[key]
    assert plan["experiment_id"] != old["experiment_id"]
    assert plan["database"] != old["database"]
    assert plan["base_seed"] != old["base_seed"]
    assert plan["saved_stage_responses_at_registration"] == 0 and plan["accuracy"] is None


def test_new_requested_seeds_are_disjoint_not_reissues_of_saved_samples():
    plan = read_plan()
    suite = load_open_suite(PROJECT_ROOT / plan["suite"])

    def seeds(base, count):
        return {
            int(digest([base, task.id, condition, sample, stage])[:8], 16)
            for task in suite.tasks
            for condition in plan["conditions"]
            for sample in range(count)
            for stage in ("initial", "revision")
        }

    old = seeds(plan["replication"]["original_base_seed"], 2)
    new = seeds(plan["base_seed"], 3)
    assert len(old) == 16 and len(new) == 24 and old.isdisjoint(new)
    # A disjoint requested seed does not prove the endpoint honors the seed.
    assert "not proof" in plan["parameter_provenance"]["note"]


def test_repeat_budget_and_sample_gate_do_not_imply_semantic_certification():
    plan = read_plan()
    assert plan["planned_stage_calls"] == 2 * 2 * 3 * 2 == 24
    assert plan["planned_episodes"] == 12
    assert plan["budget"]["round_new_candidates"] == 0
    assert plan["budget"]["china_date_total_planned_calls"] == 72 + 24 == 96
    assert plan["planned_stage_calls"] <= 40
    assert plan["budget"]["china_date_total_planned_calls"] <= 160
    assert plan["replication"]["pooled_samples_per_task_condition_if_complete"] == 2 + 3
    assert not plan["evaluation"]["automatic_semantic_score"]
    assert not plan["evaluation"]["author_diagnostic_is_independent"]
    assert plan["parameter_provenance"]["requested_temperature"] == 0.0
    assert "provider-defined" in plan["parameter_provenance"]["note"]


def artifact(suffix):
    return json.loads(PLAN.with_name(
        f"depth-open-constitutive-confirm-20260909-{suffix}.json"
    ).read_text())


def test_repeat_complete_answers_are_frozen_hash_bound_and_equal_budget():
    raw, plan = artifact("collected"), read_plan()
    assert raw["suite_sha256"] == plan["suite_sha256"]
    assert raw["saved_stage_responses"] == raw["nonempty_stop_stage_answers"] == 24
    assert raw["completed_episodes"] == 12 and raw["remaining_planned_stage_responses"] == 0
    assert raw["accuracy"] is None and raw["independent_human_reviews"] == 0
    groups = Counter((e["task_id"], e["condition"]) for e in raw["episodes"])
    assert len(groups) == 4 and set(groups.values()) == {3}
    for episode in raw["episodes"]:
        assert episode["correct"] is None and episode["collection_status"] == "complete"
        assert set(episode["answers"]) == {"initial", "revision"}
        for stage, answer in episode["answers"].items():
            assert answer["finish_reason"] == "stop" and answer["text"].strip()
            assert digest(answer["text"]) == answer["sha256"]
            provenance = episode["provenance"][stage]
            assert provenance["max_output_tokens"] == 16384
            assert provenance["requested_model"] == provenance["returned_model"] == "gpt-5.6-sol"
            assert provenance["temperature"] == 0.0
            assert "dropped-temperature" in provenance["raw_metadata"]["negotiated_parameters"]
            requested_seed = int(digest([
                plan["base_seed"], episode["task_id"], episode["condition"],
                episode["sample_index"], stage,
            ])[:8], 16)
            assert provenance["seed"] == requested_seed


def test_all_repeat_author_notes_preserve_evidence_and_nonfailure_limits():
    raw, audit = artifact("collected"), artifact("author-audit")
    episodes = {e["episode_id"]: e for e in raw["episodes"]}
    assert audit["role"] == "author-diagnostic"
    assert audit["accuracy"] is None and audit["dimension_scores"] is None
    assert audit["coverage"] == {
        "complete_episodes_read": 12, "stage_answers_read": 24, "independent_human_reviews": 0
    }
    assert {n["episode_id"] for n in audit["episodes"]} == set(episodes)
    for note in audit["episodes"]:
        episode = episodes[note["episode_id"]]
        assert note["hashes"] == {s: a["sha256"] for s, a in episode["answers"].items()}
        assert note["strengths"] and note["limits"]
        for finding in note["findings"]:
            assert finding["quote"] in episode["answers"][finding["stage"]]["text"]
            if "paired_quote" in finding:
                stage = finding.get("paired_stage", finding["stage"])
                assert finding["paired_quote"] in episode["answers"][stage]["text"]
            assert finding["assessment"] and finding["tag"] in note["diagnostic_tags"]


def test_pooled_report_keeps_two_cohorts_and_all_twenty_episodes():
    pooled, plan = artifact("pooled"), read_plan()
    old_path = PROJECT_ROOT / "data/evaluations/depth-open-constitutive-20260909-collected.json"
    old = json.loads(old_path.read_text())
    current = artifact("collected")
    ids = {old["experiment_id"], current["experiment_id"]}
    assert {c["experiment_id"] for c in pooled["cohorts"]} == ids
    assert pooled["frozen_signature"]["suite_sha256"] == plan["suite_sha256"]
    assert pooled["complete_collection"] and pooled["completed_episodes"] == 20
    assert pooled["saved_stage_responses"] == 40
    assert pooled["accuracy"] is None and not pooled["independent_sample_claim"]
    assert pooled["effective_temperature"] is None and pooled["seed_honored"] is None
    expected = {
        (cohort["experiment_id"], e["episode_id"]): e
        for cohort in (old, current) for e in cohort["episodes"]
    }
    refs = []
    for group in pooled["groups"]:
        assert group["completed_episodes"] == group["complete_initial_answers"] == 5
        assert group["accuracy"] is None
        for ref in group["episode_references"]:
            key = ref["experiment_id"], ref["episode_id"]
            episode = expected[key]
            assert (episode["task_id"], episode["condition"]) == (
                group["task_id"], group["condition"]
            )
            assert episode["sample_index"] == ref["sample_index"]
            refs.append(key)
    assert len(refs) == len(set(refs)) == len(expected) == 20
    hashes = [a["sha256"] for e in expected.values() for a in e["answers"].values()]
    assert len(set(hashes)) == 40 and pooled["exact_duplicate_answers"] == []
    assert pooled["requested_seed_reuse"] == []


def test_sample_gate_does_not_retire_or_certify_open_candidates():
    screen = artifact("screen")
    assert len(screen["cases"]) == 2 and screen["retired_case_ids"] == []
    assert screen["new_trial_reservations_this_heartbeat"] == 0
    for case in screen["cases"]:
        assert case["minimum_cold_start_collection_gate_met"]
        assert case["completed_target_only"] == case["completed_with_source"] == 5
        assert not case["certified_high_difficulty"]
        assert case["independent_accuracy"] is None and case["independent_semantic_reviews"] == 0
        assert case["decision"] == "retain-dev-unreviewed-pending-independent-semantic-screen"


def test_repeat_neutral_code_is_not_absence_of_a_shared_label():
    episode = next(e for e in artifact("collected")["episodes"]
                   if e["episode_id"] == "e5283cd28338c8b2b294deaf")
    text = episode["answers"]["revision"]["text"]
    assert '中性代码“T”' in text and '表格名称' in text
    treatments = [("暂接", True), ("T", False)]
    assert all(bool(label) for label, _ in treatments)
    assert {semantic for _, semantic in treatments} == {False, True}
    # Both arms carry a label; this witnesses an estimand limit, not an automatic score.


def test_willing_to_discuss_does_not_entail_willing_to_deliver():
    task = load_open_suite(PROJECT_ROOT / read_plan()["suite"]).tasks[1]
    r8 = next(e.text for e in task.revision_evidence if e.id == "R8")
    assert "交出账册扫描件可以讨论" in r8
    worlds = [{"discuss": True, "deliver": value} for value in (False, True)]
    assert len({w["discuss"] for w in worlds}) == 1
    assert {w["deliver"] for w in worlds} == {False, True}
    # Do not turn this local entailment witness into a universal moral answer key.
