"""ATIB-100 command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Ensure repo root and apps/api are importable when run as a module.
_REPO = Path(__file__).resolve().parents[1]
_API = _REPO / "apps" / "api"
for path in (_REPO, _API):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ATIB-100 temporal integrity benchmark")
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="Generate dataset and independent ground truth")
    gen.add_argument("--count", type=int, default=100)
    gen.add_argument("--seed", type=int, default=20261220)

    sub.add_parser("validate", help="Validate dataset invariants")

    run = sub.add_parser("run", help="Execute benchmark approaches")
    run.add_argument("--mode", choices=["mock", "live"], required=True)
    run.add_argument("--limit", type=int, default=None)
    run.add_argument(
        "--full",
        action="store_true",
        help="Run all 100 scenarios (live scoring only when combined with --mode live)",
    )
    run.add_argument(
        "--approaches",
        default="static_rag,timestamp_filtered_rag,afterfact",
        help="Comma-separated approach names",
    )

    args = parser.parse_args(argv)

    if args.command == "generate":
        from benchmark.generator.generate import generate_dataset

        manifest = generate_dataset(seed=args.seed, count=args.count)
        print(json.dumps(manifest, indent=2))
        return 0

    if args.command == "validate":
        from benchmark.validate import validate_dataset

        result = validate_dataset()
        print(json.dumps(result, indent=2))
        return 0

    if args.command == "run":
        from benchmark.run import run_benchmark

        approaches = [a.strip() for a in args.approaches.split(",") if a.strip()]
        result = run_benchmark(
            mode=args.mode,
            limit=args.limit,
            full=args.full,
            approaches=approaches,
        )
        print(json.dumps({"run_dir": result["run_dir"], "summary": result["summary"]}, indent=2))
        if args.mode == "mock":
            print(
                "\nNOTE: mock run is non-scoring and must not populate public X/Y placeholders.",
                file=sys.stderr,
            )
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
