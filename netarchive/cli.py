from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from .config import load_config
from .runner import run_all_targets


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="netarchive")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run all configured backups")
    run_parser.add_argument("config", help="Path to JSON/JSONC config")
    run_parser.add_argument(
        "--dry-run", action="store_true", help="Print planned actions only"
    )
    run_parser.add_argument(
        "--jobs",
        type=positive_int,
        default=None,
        help="Override settings.concurrency.jobs for this run",
    )

    validate_parser = subparsers.add_parser("validate", help="Validate config")
    validate_parser.add_argument("config", help="Path to JSON/JSONC config")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "validate":
        config = load_config(Path(args.config))
        print(json.dumps(config.to_dict(), indent=2, ensure_ascii=False))
        return 0

    if args.command == "run":
        config = load_config(Path(args.config))
        jobs = args.jobs if args.jobs is not None else config.settings.concurrency.jobs
        return asyncio.run(run_all_targets(config, dry_run=args.dry_run, jobs=jobs))

    parser.error(f"Unknown command: {args.command}")
    return 2


def positive_int(value: str) -> int:
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("value must be >= 1")
    return parsed
