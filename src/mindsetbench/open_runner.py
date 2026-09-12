"""Collect two-wave open answers without inventing machine-graded correctness."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from pydantic import Field, model_validator

from mindsetbench.models.prompt import Condition
from mindsetbench.models.run import ModelRequest, ModelResponse
from mindsetbench.open_tasks import (
    SYSTEM,
    TEMPLATE,
    OpenSuite,
    StrictModel,
    build_open_prompt,
    canonical,
    digest,
)
from mindsetbench.runner.executor import _generate_with_retry


class OpenRunConfig(StrictModel):
    experiment_id: str = Field(min_length=1)
    model: str = Field(min_length=1)
    endpoint: str = Field(min_length=1)
    conditions: list[Condition] = Field(min_length=1, max_length=2)
    samples_per_item: int = Field(default=2, ge=1, le=5)
    seed: int = 20260908
    max_output_tokens: int = Field(default=8192, ge=1, le=16384)
    concurrency: int = Field(default=2, ge=1, le=2)
    max_retries: int = Field(default=1, ge=0, le=1)
    request_timeout_seconds: float = Field(default=480, gt=0, le=480)

    @model_validator(mode="after")
    def valid_conditions(self):
        if len(set(self.conditions)) != len(self.conditions) or not set(self.conditions) <= {
            Condition.TARGET_ONLY,
            Condition.WITH_SOURCE,
        }:
            raise ValueError("unique target-only/with-source conditions required")
        return self


class OpenStore:
    """Append-only stage results; an interrupted revision never reissues its initial."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path)
        self.connection.executescript(
            "CREATE TABLE IF NOT EXISTS open_experiments "
            "(id TEXT PRIMARY KEY, snapshot_json TEXT NOT NULL);"
            "CREATE TABLE IF NOT EXISTS open_stages "
            "(experiment_id TEXT NOT NULL, task_id TEXT NOT NULL, condition TEXT NOT NULL, "
            "sample_index INTEGER NOT NULL, stage TEXT NOT NULL, record_json TEXT NOT NULL, "
            "PRIMARY KEY(experiment_id, task_id, condition, sample_index, stage));"
        )

    def close(self):
        self.connection.close()

    def register(self, suite: OpenSuite, config: OpenRunConfig):
        if len(suite.tasks) * len(config.conditions) * config.samples_per_item * 2 > 40:
            raise ValueError("open pilot cap is 40 planned stage calls per run")
        snapshot = canonical(
            {
                "suite": suite.model_dump(mode="json"),
                "suite_sha256": digest(suite),
                "config": config.model_dump(mode="json"),
                "template_version": TEMPLATE,
                "system": SYSTEM,
            }
        )
        old = self.connection.execute(
            "SELECT snapshot_json FROM open_experiments WHERE id=?", (config.experiment_id,)
        ).fetchone()
        if old and old[0] != snapshot:
            raise ValueError("open suite/config/template drift; use a new experiment ID")
        self.connection.execute(
            "INSERT OR IGNORE INTO open_experiments VALUES (?,?)", (config.experiment_id, snapshot)
        )
        self.connection.commit()

    def get(self, key):
        row = self.connection.execute(
            "SELECT record_json FROM open_stages WHERE experiment_id=? AND task_id=? "
            "AND condition=? AND sample_index=? AND stage=?",
            key,
        ).fetchone()
        return json.loads(row[0]) if row else None

    def save(self, key, record):
        # Do not silently overwrite even an equivalent answer; duplicates are bugs.
        self.connection.execute(
            "INSERT INTO open_stages VALUES (?,?,?,?,?,?)", (*key, canonical(record))
        )
        self.connection.commit()


async def collect_open(suite, config, provider, store):
    store.register(suite, config)
    # Check all stored stages before sending even one new request.
    export_open(store.path, config.experiment_id)
    semaphore = asyncio.Semaphore(config.concurrency)
    failed = asyncio.Event()

    async def episode(task, condition, sample_index):
        previous = None
        for stage in ("initial", "revision"):
            if stage == "revision" and (
                previous["response"]["finish_reason"] != "stop"
                or not previous["response"]["text"].strip()
            ):
                # A truncated/empty initial is an incomplete episode, not semantic failure.
                return
            prompt = build_open_prompt(
                suite,
                task,
                condition,
                stage,
                previous["response"]["text"] if previous else None,
            )
            seed = int(digest([config.seed, task.id, condition.value, sample_index, stage])[:8], 16)
            request = ModelRequest(
                model=config.model,
                prompt=prompt,
                seed=seed,
                max_output_tokens=config.max_output_tokens,
                metadata={"stage": stage, "sample_index": sample_index},
            )
            key = (config.experiment_id, task.id, condition.value, sample_index, stage)
            record = store.get(key)
            if record is not None:
                if record["request"] != request.model_dump(mode="json") or (
                    record["response_sha256"] != digest(record["response"])
                ):
                    raise ValueError("saved prompt/request/response drift; refusing resume")
                ModelResponse.model_validate(record["response"])
            else:
                async with semaphore:
                    if failed.is_set():
                        return
                    try:
                        response = await _generate_with_retry(provider, request, config.max_retries)
                    except BaseException:
                        failed.set()
                        raise
                record = {
                    "request": request.model_dump(mode="json"),
                    "response": response.model_dump(mode="json"),
                    "response_sha256": digest(response),
                    "review_status": "pending-human-review",
                    "correct": None,
                    "created_at": datetime.now(UTC).isoformat(),
                }
                store.save(key, record)
            previous = record

    jobs = [
        (task, condition, sample)
        for task in suite.tasks
        for condition in config.conditions
        for sample in range(config.samples_per_item)
    ]
    # One full episode first; auth/permanent configuration failure doesn't fan out.
    await episode(*jobs[0])
    pending = [asyncio.create_task(episode(*job)) for job in jobs[1:]]
    if pending:
        try:
            await asyncio.gather(*pending)
        except BaseException:
            # Drain already launched requests so returned answers aren't discarded.
            await asyncio.gather(*pending, return_exceptions=True)
            raise


def export_open(database, experiment_id, *, blinded=False):
    """Read-only export, with labels/prompts removed for a reviewer packet."""
    with sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True) as conn:
        snapshot_row = conn.execute(
            "SELECT snapshot_json FROM open_experiments WHERE id=?", (experiment_id,)
        ).fetchone()
        if snapshot_row is None:
            raise ValueError("unknown open experiment")
        snapshot = json.loads(snapshot_row[0])
        rows = conn.execute(
            "SELECT task_id,condition,sample_index,stage,record_json FROM open_stages "
            "WHERE experiment_id=? ORDER BY task_id,condition,sample_index,stage",
            (experiment_id,),
        ).fetchall()
    suite = OpenSuite.model_validate(snapshot["suite"])
    config = OpenRunConfig.model_validate(snapshot["config"])
    if digest(suite) != snapshot["suite_sha256"] or config.experiment_id != experiment_id:
        raise ValueError("frozen open suite hash mismatch")
    grouped = {}
    for task_id, condition, sample, stage, raw in rows:
        if (
            task_id not in {t.id for t in suite.tasks}
            or condition not in {c.value for c in config.conditions}
            or not 0 <= sample < config.samples_per_item
            or stage not in {"initial", "revision"}
        ):
            raise ValueError("stage not in the frozen experiment design")
        record = json.loads(raw)
        ModelResponse.model_validate(record["response"])
        if digest(record["response"]) != record["response_sha256"]:
            raise ValueError("saved response hash mismatch")
        grouped.setdefault((task_id, condition, sample), {})[stage] = record
    episodes = []
    tasks = {task.id: task for task in suite.tasks}
    for (task_id, condition, sample), stages in grouped.items():
        if "initial" not in stages:
            raise ValueError("revision without an initial answer")
        for stage, record in stages.items():
            prompt = build_open_prompt(
                suite,
                tasks[task_id],
                Condition(condition),
                stage,
                stages["initial"]["response"]["text"] if stage == "revision" else None,
            )
            seed = int(digest([config.seed, task_id, condition, sample, stage])[:8], 16)
            expected = ModelRequest(
                model=config.model,
                prompt=prompt,
                seed=seed,
                max_output_tokens=config.max_output_tokens,
                metadata={"stage": stage, "sample_index": sample},
            )
            if record["request"] != expected.model_dump(mode="json"):
                raise ValueError("exact prompt replay mismatch")
        complete = len(stages) == 2 and all(
            r["response"]["finish_reason"] == "stop" and r["response"]["text"].strip()
            for r in stages.values()
        )
        item = {
            "episode_id": digest([experiment_id, task_id, condition, sample])[:24],
            "task_id": task_id,
            "collection_status": "complete" if complete else "incomplete",
            "review_status": "pending-human-review",
            "correct": None,
            "answers": {
                stage: {
                    "text": r["response"]["text"],
                    "sha256": digest(r["response"]["text"]),
                    "finish_reason": r["response"]["finish_reason"],
                }
                for stage, r in stages.items()
            },
        }
        if not blinded:
            item.update(condition=condition, sample_index=sample, records=stages)
        episodes.append(item)
    episodes.sort(key=lambda item: item["episode_id"])
    return {
        "protocol": TEMPLATE,
        "suite_sha256": digest(suite),
        "planned_episodes": len(suite.tasks) * len(config.conditions) * config.samples_per_item,
        "saved_stage_responses": len(rows),
        "completed_episodes": sum(e["collection_status"] == "complete" for e in episodes),
        "reviewed_episodes": 0,
        "accuracy": None,
        "condition_labels_hidden": blinded,
        "limitation": "Collection only, not difficulty evidence. "
        "Source may be inferred from prose. "
        "Two fixed evidence waves, not an adaptive query environment. No automatic semantic score.",
        "rubric": [r.model_dump(mode="json") for r in suite.rubric],
        "episodes": episodes,
    }
