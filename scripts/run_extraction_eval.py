#!/usr/bin/env python3
"""Run rule-based vs LLM extraction evaluation.

Default: rule-based + mocked LLM aligned to ground truth (deterministic).
Live OpenAI: set OPENAI_API_KEY and pass --live.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "apps" / "api"))

from afterfact.llm_extraction.evaluate import (  # noqa: E402
    build_mock_response_from_ground_truth,
    evaluate_dataset,
)
from afterfact.llm_extraction.provider import MockLlmProvider, OpenAILlmProvider  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dataset",
        default=str(REPO / "benchmark" / "extraction_eval" / "dataset_v1.json"),
    )
    parser.add_argument("--live", action="store_true")
    parser.add_argument(
        "--out",
        default=str(REPO / "benchmark" / "extraction_eval" / "results_latest.json"),
    )
    args = parser.parse_args()
    dataset_path = Path(args.dataset)

    payload = json.loads(dataset_path.read_text(encoding="utf-8"))
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

    if args.live:
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            report = {
                "status": "NOT_RUN",
                "reason": "OPENAI_API_KEY missing",
                "timestamp": datetime.now(UTC).isoformat(),
                "dataset_version": payload.get("dataset_version"),
                "provider": "openai",
                "model": model,
            }
            Path(args.out).write_text(json.dumps(report, indent=2), encoding="utf-8")
            print(json.dumps(report, indent=2))
            return 2
        # Live: one provider reused; scores reflect real model behaviour.
        provider = OpenAILlmProvider(key)
        result = evaluate_dataset(
            dataset_path, llm_provider=provider, model=model, run_llm=True
        )
        result["llm_mode"] = "live"
    else:
        # Deterministic: per-case mock is applied by averaging over case-specific mocks.
        per_case_llm = []
        from afterfact.llm_extraction.evaluate import (  # noqa: E402
            _llm_outcomes,
            _rule_outcomes_from_text,
            score_case,
        )

        rule_scores = []
        llm_scores = []
        for case in payload["cases"]:
            rule_scores.append(
                {"id": case["id"], **score_case(case, _rule_outcomes_from_text(case["source_text"]))}
            )
            mock = MockLlmProvider(build_mock_response_from_ground_truth(case))
            llm_scores.append(
                {
                    "id": case["id"],
                    **score_case(
                        case, _llm_outcomes(case["source_text"], mock, model="mock")
                    ),
                }
            )
            per_case_llm.append(case["id"])
        n = len(rule_scores)

        def agg(scores):
            return {
                "cases": n,
                "mean_exact_match_rate": sum(s["exact_match_rate"] for s in scores) / n,
                "mean_precision": sum(s["precision"] for s in scores) / n,
                "mean_recall": sum(s["recall"] for s in scores) / n,
                "mean_f1": sum(s["f1"] for s in scores) / n,
                "total_unsupported_extractions": sum(
                    s["unsupported_field_extractions"] for s in scores
                ),
                "per_case": scores,
            }

        result = {
            "dataset_version": payload.get("dataset_version"),
            "rule_based": agg(rule_scores),
            "llm": agg(llm_scores),
            "llm_mode": "mock_ground_truth_aligned",
        }

    result["timestamp"] = datetime.now(UTC).isoformat()
    result["provider"] = "openai" if args.live else "mock"
    result["model"] = model if args.live else "mock"
    result["prompt_version"] = "1.0.0"
    Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
