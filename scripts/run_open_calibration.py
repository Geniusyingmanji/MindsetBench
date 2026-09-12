"""Open collection entry point; shares the existing depth lock and safe Matrix auth."""

import argparse
import asyncio
import fcntl
import json

from run_depth_calibration import ENDPOINT, ROOT, get_credential

from mindsetbench.models.prompt import Condition
from mindsetbench.open_runner import OpenRunConfig, OpenStore, collect_open, export_open
from mindsetbench.open_tasks import digest, load_open_suite
from mindsetbench.runner.providers import OpenAICompatibleProvider, ProviderError


def run(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--open-suite", required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--experiment-id", required=True)
    parser.add_argument("--model", default="gpt-5.6-sol")
    parser.add_argument("--endpoint", default=ENDPOINT)
    parser.add_argument("--api-key-env", default="MINDSETBENCH_API_KEY")
    parser.add_argument("--conditions", nargs="+", default=["target-only", "with-source"])
    parser.add_argument("--samples-per-item", type=int, default=2)
    parser.add_argument("--seed", type=int, default=20260908)
    parser.add_argument("--max-output-tokens", type=int, default=8192)
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--max-retries", type=int, default=1)
    parser.add_argument("--request-timeout-seconds", type=float, default=480)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--export", action="store_true")
    parser.add_argument("--blinded", action="store_true")
    args = parser.parse_args(argv)
    suite = load_open_suite(args.open_suite)
    config = OpenRunConfig(
        **{
            k: v
            for k, v in vars(args).items()
            if k in OpenRunConfig.model_fields and k != "conditions"
        },
        conditions=[Condition(c) for c in args.conditions],
    )
    planned = len(suite.tasks) * len(config.conditions) * config.samples_per_item * 2
    if planned > 40:
        raise ValueError("open pilot cap is 40 planned stage calls")
    if args.export:
        print(
            json.dumps(
                export_open(args.database, args.experiment_id, blinded=args.blinded),
                ensure_ascii=False,
                indent=2,
            )
        )
        return
    if args.validate_only:
        print(f"open_tasks={len(suite.tasks)} suite_sha256={digest(suite)} planned_calls={planned}")
        return
    if args.endpoint != ENDPOINT:
        raise ValueError("this bounded collection wrapper only sends data to approved Matrix")
    lock_path = ROOT / "artifacts/runs/depth-calibration.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("depth calibration already running; no new requests sent") from None
        store = OpenStore(args.database)
        try:
            # Drift/cap check precedes authentication or any network calls.
            store.register(suite, config)
            provider = OpenAICompatibleProvider(
                args.endpoint,
                get_credential(args.api_key_env, args.endpoint),
                timeout_seconds=config.request_timeout_seconds,
            )
            print(f"suite_sha256={digest(suite)} planned_stage_calls={planned}", flush=True)
            asyncio.run(collect_open(suite, config, provider, store))
        except ProviderError as exc:
            # Some endpoints echo request bodies in error detail; do not surface them.
            raise SystemExit(
                f"open collection stopped: provider failure (retryable={exc.retryable}); "
                "saved answers retained, no semantic failure assigned"
            ) from None
        finally:
            store.close()
    report = export_open(args.database, args.experiment_id)
    print(
        json.dumps(
            {k: v for k, v in report.items() if k not in {"episodes", "rubric"}}, ensure_ascii=False
        )
    )


if __name__ == "__main__":
    run()
