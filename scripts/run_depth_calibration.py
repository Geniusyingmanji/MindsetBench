"""Bounded, locked Matrix calibration with immutable data snapshots and safe auth.

Accepts the same flags as ``mb run`` (without the ``run`` word). Environment auth
takes priority; macOS Keychain fallback is restricted to the approved Matrix URL.
The lock is process-scoped, automatically released after crashes, and must not be
deleted while a run is active. No credential is written to the experiment DB.
"""

import fcntl
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from mindsetbench.cli import build_parser, main
from mindsetbench.data import load_cases
from mindsetbench.prompting import condition_is_applicable
from mindsetbench.runner.store import ResultStore

ROOT = Path(__file__).resolve().parents[1]
ENDPOINT = "https://matrixllm.alipay.com/v1/chat/completions"


def get_credential(env_name, endpoint):
    if os.environ.get(env_name):
        return os.environ[env_name]
    if sys.platform != "darwin" or endpoint != ENDPOINT:
        raise ValueError(f"set {env_name}; task Keychain fallback is Matrix-only on macOS")
    result = subprocess.run(
        [
            "security",
            "find-generic-password",
            "-s",
            "MindsetBench:matrixllm.alipay.com",
            "-a",
            "gpt56-evaluation",
            "-w",
        ],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if result.returncode or not result.stdout.strip():
        raise ValueError("task credential unavailable; configure the API environment variable")
    return result.stdout.strip()


def snapshot_dataset(database, experiment_id, cases):
    payload = json.dumps(
        [c.model_dump(mode="json") for c in cases],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode()).hexdigest()
    with ResultStore(database) as store:
        # Kept in the run database, so retiring an uncommitted seed remains reversible.
        connection = store._connection
        connection.execute(
            "CREATE TABLE IF NOT EXISTS dataset_snapshots "
            "(experiment_id TEXT PRIMARY KEY, sha256 TEXT NOT NULL, cases_json TEXT NOT NULL)"
        )
        old = connection.execute(
            "SELECT sha256 FROM dataset_snapshots WHERE experiment_id=?", (experiment_id,)
        ).fetchone()
        if old and old[0] != digest:
            raise ValueError("dataset changed under existing experiment ID; use a new ID")
        if not old and store.trial_count(experiment_id):
            raise ValueError(
                "legacy experiment has no preregistered snapshot; "
                "use mb run only after manual hash audit"
            )
        connection.execute(
            "INSERT OR IGNORE INTO dataset_snapshots VALUES (?,?,?)",
            (experiment_id, digest, payload),
        )
        connection.commit()
    return digest


def run(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--open-suite" in argv:
        from run_open_calibration import run as run_open

        return run_open(argv)
    args = build_parser().parse_args(["run", *argv])
    from mindsetbench.models.prompt import Condition

    cases = load_cases(args.dataset)
    planned = args.samples_per_item * sum(
        condition_is_applicable(case.prompt_view(), Condition(condition))
        for case in cases
        for condition in args.conditions
    )
    if planned > 120 or args.max_output_tokens > 16384 or args.concurrency > 4:
        raise ValueError("per-round cap: 120 trials, 16384 completion tokens, concurrency 4")
    lock_path = ROOT / "artifacts/runs/depth-calibration.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(
                "a guarded depth calibration is already running; do not duplicate it"
            ) from None
        digest = snapshot_dataset(args.database, args.experiment_id, cases)
        os.environ[args.api_key_env] = get_credential(args.api_key_env, args.endpoint)
        print(f"dataset_sha256={digest} planned_trials={planned}", flush=True)
        main(["run", *argv])


if __name__ == "__main__":
    try:
        run()
    except (ValueError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(str(exc)) from None
