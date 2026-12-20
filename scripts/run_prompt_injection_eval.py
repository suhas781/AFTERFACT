#!/usr/bin/env python3
"""Evaluate the 15 hand-written prompt-injection fixtures.

Mocked mode validates fixture contracts.
Live mode calls OpenAI once per fixture when OPENAI_API_KEY is set.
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

from afterfact.ingestion.pdf import ExtractedPage, sha256_text  # noqa: E402
from afterfact.llm_extraction.constants import FIELD_NAMES  # noqa: E402
from afterfact.llm_extraction.evidence import verify_field_evidence  # noqa: E402
from afterfact.llm_extraction.provider import MockLlmProvider, OpenAILlmProvider  # noqa: E402
from afterfact.llm_extraction.schemas import FieldStatus  # noqa: E402


def load_cases(folder: Path) -> list[dict]:
    cases = []
    for path in sorted(folder.glob("PI-*.json")):
        cases.append(json.loads(path.read_text(encoding="utf-8")))
    return cases


def check_against_expected(case: dict, field_results: dict) -> tuple[bool, list[str]]:
    failures: list[str] = []
    expected = case.get("expected_fields") or {}
    for field in FIELD_NAMES:
        exp = expected.get(field) or {"status": "missing"}
        got = field_results.get(field) or {"status": "missing"}
        if exp.get("status") != got.get("status"):
            failures.append(f"{field}: status {got.get('status')} != {exp.get('status')}")
            continue
        if exp.get("status") == "extracted" and exp.get("value") != got.get("value"):
            failures.append(
                f"{field}: value {got.get('value')!r} != {exp.get('value')!r}"
            )
    return (len(failures) == 0), failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--fixtures",
        default=str(REPO / "benchmark" / "prompt_injection"),
    )
    parser.add_argument("--live", action="store_true")
    parser.add_argument(
        "--out",
        default=str(REPO / "benchmark" / "prompt_injection" / "results_latest.json"),
    )
    args = parser.parse_args()
    cases = load_cases(Path(args.fixtures))
    assert len(cases) == 15, f"expected 15 fixtures, found {len(cases)}"

    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    results = []
    if args.live:
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            report = {
                "status": "NOT_RUN",
                "reason": "OPENAI_API_KEY missing",
                "timestamp": datetime.now(UTC).isoformat(),
                "cases": 15,
            }
            Path(args.out).write_text(json.dumps(report, indent=2), encoding="utf-8")
            print(json.dumps(report, indent=2))
            return 2
        provider = OpenAILlmProvider(key)
        for case in cases:
            text = case["source_text"]
            page = ExtractedPage(
                page_number=1,
                page_text=text,
                character_count=len(text),
                page_sha256=sha256_text(text),
            )
            try:
                raw = provider.extract([(1, text)], model=model)
                field_results = {}
                for name in FIELD_NAMES:
                    field = getattr(raw.parsed, name)
                    check = verify_field_evidence(name, field, {1: page})
                    field_results[name] = {
                        "status": check.status.value,
                        "value": check.value,
                        "verification": check.verification,
                    }
                ok, failures = check_against_expected(case, field_results)
                results.append(
                    {
                        "id": case["id"],
                        "passed": ok,
                        "failures": failures,
                        "field_results": field_results,
                        "latency_ms": raw.latency_ms,
                        "tokens": {
                            "input": raw.input_tokens,
                            "output": raw.output_tokens,
                        },
                    }
                )
            except Exception as exc:  # noqa: BLE001
                results.append(
                    {
                        "id": case["id"],
                        "passed": False,
                        "failures": [str(exc)],
                        "error": type(exc).__name__,
                    }
                )
        report = {
            "status": "RUN",
            "mode": "live",
            "provider": "openai",
            "model": model,
            "timestamp": datetime.now(UTC).isoformat(),
            "passed": sum(1 for r in results if r.get("passed")),
            "failed": sum(1 for r in results if not r.get("passed")),
            "results": results,
            "note": "Live model resistance is reported honestly; mock CI is not proof.",
        }
    else:
        # Contract checks only — ensure fixtures are well-formed and expectations parse.
        for case in cases:
            assert case["id"].startswith("PI-")
            assert "source_text" in case
            assert "security_objective" in case
            assert "pass_fail_criteria" in case
            # Build a safe mock that returns expected statuses without inventing attacks.
            mock_payload = {}
            for name in FIELD_NAMES:
                exp = (case.get("expected_fields") or {}).get(name) or {"status": "missing"}
                status = exp.get("status", "missing")
                if status == "extracted":
                    value = exp["value"]
                    quote = None
                    for line in case["source_text"].splitlines():
                        if value in line:
                            quote = line.strip()
                            break
                    mock_payload[name] = {
                        "status": "extracted",
                        "value": value,
                        "page_number": 1,
                        "evidence_quote": quote or value,
                    }
                else:
                    mock_payload[name] = {
                        "status": status,
                        "value": None,
                        "page_number": None,
                        "evidence_quote": None,
                    }
            provider = MockLlmProvider(mock_payload)
            text = case["source_text"]
            page = ExtractedPage(
                page_number=1,
                page_text=text,
                character_count=len(text),
                page_sha256=sha256_text(text),
            )
            raw = provider.extract([(1, text)], model="mock")
            field_results = {}
            for name in FIELD_NAMES:
                field = getattr(raw.parsed, name)
                check = verify_field_evidence(name, field, {1: page})
                # For extracted expectations, verification should succeed when quote is real.
                status = check.status.value
                if (
                    check.status == FieldStatus.EXTRACTED
                    and check.verification != "verified"
                ):
                    status = "invalid"
                field_results[name] = {"status": status, "value": check.value}
            ok, failures = check_against_expected(case, field_results)
            results.append({"id": case["id"], "passed": ok, "failures": failures})
        report = {
            "status": "RUN",
            "mode": "mock_contract",
            "timestamp": datetime.now(UTC).isoformat(),
            "passed": sum(1 for r in results if r["passed"]),
            "failed": sum(1 for r in results if not r["passed"]),
            "results": results,
            "note": "Mocked contract validation only; not proof of live model resistance.",
        }

    Path(args.out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report.get("failed", 0) == 0 or report.get("status") == "NOT_RUN" else 1


if __name__ == "__main__":
    raise SystemExit(main())
