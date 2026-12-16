"""Plan by default. Network execution always requires explicit consent flags."""

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from mindsetbench.runner.providers import MockProvider, OpenAICompatibleProvider, ProviderError
from mindsetbench.runner.unified import SUITES, plan, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", choices=["plan", "mock", "live"], default="plan")
    parser.add_argument(
        "--suites", nargs="+", choices=SUITES, default=["lenses", "recognition", "rules", "ultra"]
    )
    parser.add_argument("--paired", type=Path)
    parser.add_argument("--models", nargs="+")
    parser.add_argument("--limit", type=int, help="maximum logical calls this invocation")
    parser.add_argument("--tokens", type=int, default=1024)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--db", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    models = args.models or ["offline"]
    if (
        min(args.tokens, args.repeats) < 1
        or len(set(models)) != len(models)
        or len(set(args.suites)) != len(args.suites)
    ):
        parser.error("invalid configuration")
    counts = plan(args.suites, models, args.repeats, args.paired)
    if args.mode == "plan":
        print(
            json.dumps(
                dict(**counts, max_requested_output_tokens=counts["total"] * args.tokens), indent=2
            )
        )
        return
    if not args.db or not args.limit or args.limit < 1:
        parser.error("supply --db and positive --limit")
    if args.report and args.report.exists():
        parser.error("report already exists")
    if args.mode == "live":
        endpoint = os.environ.get("MB_ENDPOINT", "")
        key = os.environ.get("MB_KEY", "")
        url = urlsplit(endpoint)
        if (
            not args.models
            or not key
            or not url.hostname
            or url.username
            or url.password
            or url.query
            or url.fragment
            or not (
                url.scheme == "https"
                or (url.scheme == "http" and url.hostname in ("127.0.0.1", "::1", "localhost"))
            )
        ):
            parser.error(
                "live needs --models, MB_KEY and MB_ENDPOINT "
                "(HTTPS or loopback HTTP, no URL credentials)"
            )
        provider = OpenAICompatibleProvider(endpoint, key)
        backend = "live:" + hashlib.sha256(endpoint.encode()).hexdigest()
    else:
        provider = MockProvider({}, default="A")
        backend = "mock:constant-A"
    try:
        summary = asyncio.run(
            run(
                args.db,
                args.suites,
                models,
                provider,
                backend=backend,
                limit=args.limit,
                repeats=args.repeats,
                tokens=args.tokens,
                seed=args.seed,
                paired=args.paired,
            )
        )
    except ProviderError:
        parser.exit(1, "Provider failure. Completed responses remain in the database.\n")
    result = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.report:
        with args.report.open("x", encoding="utf8") as handle:
            handle.write(result + "\n")
        print(
            "backend:",
            backend,
            "new calls:",
            summary["new_calls"],
            "complete:",
            summary["complete"],
        )
    else:
        print(result)


if __name__ == "__main__":
    main()
