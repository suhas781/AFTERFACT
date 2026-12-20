"""Rule-based vs LLM extraction evaluation helpers (offline / scripted)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from afterfact.ingestion.pdf import ExtractedPage, sha256_text
from afterfact.ingestion.rules import extract_rule_candidates
from afterfact.llm_extraction.constants import FIELD_NAMES, PREDICATE_MAP
from afterfact.llm_extraction.evidence import verify_field_evidence
from afterfact.llm_extraction.provider import LlmProvider, MockLlmProvider
from afterfact.llm_extraction.schemas import FieldExtraction, FieldStatus, LlmSupplierExtraction


@dataclass
class FieldOutcome:
    status: str
    value: str | None


def _rule_outcomes_from_text(source_text: str) -> dict[str, FieldOutcome]:
    page = ExtractedPage(
        page_number=1,
        page_text=source_text,
        character_count=len(source_text),
        page_sha256=sha256_text(source_text),
    )
    outcome = extract_rule_candidates([page], source_version_id=uuid4(), extraction_id=uuid4())
    results: dict[str, FieldOutcome] = {
        name: FieldOutcome(status="missing", value=None) for name in FIELD_NAMES
    }
    for name in outcome.missing_fields:
        results[name] = FieldOutcome(status="missing", value=None)
    for name in outcome.conflicting_fields:
        results[name] = FieldOutcome(status="ambiguous", value=None)
    for name in outcome.malformed_fields:
        results[name] = FieldOutcome(status="invalid", value=None)
    # Map candidates back to field names via predicate.
    pred_to_field = {v: k for k, v in PREDICATE_MAP.items()}
    for cand in outcome.candidates:
        field = pred_to_field.get(cand["predicate"])
        if field:
            results[field] = FieldOutcome(
                status="extracted", value=str(cand["object_value"].get("value"))
            )
    # Duplicates with same value still extracted in rule engine — treat as extracted.
    return results


def _llm_outcomes(
    source_text: str,
    provider: LlmProvider,
    *,
    model: str,
) -> dict[str, FieldOutcome]:
    page = ExtractedPage(
        page_number=1,
        page_text=source_text,
        character_count=len(source_text),
        page_sha256=sha256_text(source_text),
    )
    result = provider.extract([(1, source_text)], model=model)
    pages = {1: page}
    outcomes: dict[str, FieldOutcome] = {}
    for name in FIELD_NAMES:
        field: FieldExtraction = getattr(result.parsed, name)
        check = verify_field_evidence(name, field, pages)
        if check.status == FieldStatus.EXTRACTED and check.verification == "verified":
            outcomes[name] = FieldOutcome(status="extracted", value=check.value)
        elif check.status == FieldStatus.AMBIGUOUS:
            outcomes[name] = FieldOutcome(status="ambiguous", value=check.value)
        elif check.status == FieldStatus.INVALID:
            outcomes[name] = FieldOutcome(status="invalid", value=check.value)
        else:
            outcomes[name] = FieldOutcome(status="missing", value=None)
    return outcomes


def score_case(
    case: dict[str, Any],
    predicted: dict[str, FieldOutcome],
) -> dict[str, Any]:
    gt = case.get("ground_truth") or {}
    expected_missing = set(case.get("expected_missing_fields") or [])
    expected_ambiguous = set(case.get("expected_ambiguous_fields") or [])

    exact = 0
    total = len(FIELD_NAMES)
    tp = fp = fn = 0
    missing_ok = 0
    ambiguous_ok = 0
    unsupported = 0

    details: dict[str, Any] = {}
    for field in FIELD_NAMES:
        pred = predicted[field]
        if field in expected_ambiguous:
            ok = pred.status == "ambiguous"
            ambiguous_ok += int(ok)
            details[field] = {"expected": "ambiguous", "predicted": pred.status, "ok": ok}
            exact += int(ok)
            continue
        if field in expected_missing or field not in gt:
            ok = pred.status == "missing"
            missing_ok += int(ok)
            if pred.status == "extracted":
                unsupported += 1
                fp += 1
            details[field] = {"expected": "missing", "predicted": pred.status, "ok": ok}
            exact += int(ok)
            continue
        # Expected extracted value
        expected_value = gt[field]
        ok = pred.status == "extracted" and pred.value == expected_value
        if ok:
            tp += 1
            exact += 1
        elif pred.status == "extracted":
            fp += 1
        else:
            fn += 1
        details[field] = {
            "expected": expected_value,
            "predicted_status": pred.status,
            "predicted_value": pred.value,
            "ok": ok,
        }

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {
        "exact_match_fields": exact,
        "exact_match_rate": exact / total,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "missing_detection_correct": missing_ok,
        "ambiguous_detection_correct": ambiguous_ok,
        "unsupported_field_extractions": unsupported,
        "details": details,
    }


def evaluate_dataset(
    dataset_path: Path,
    *,
    llm_provider: LlmProvider | None = None,
    model: str = "mock",
    run_llm: bool = True,
) -> dict[str, Any]:
    payload = json.loads(dataset_path.read_text(encoding="utf-8"))
    cases = payload["cases"]
    provider = llm_provider or MockLlmProvider()

    rule_scores: list[dict[str, Any]] = []
    llm_scores: list[dict[str, Any]] = []
    for case in cases:
        text = case["source_text"]
        rule_pred = _rule_outcomes_from_text(text)
        rule_scores.append({"id": case["id"], **score_case(case, rule_pred)})
        if run_llm:
            # For offline deterministic eval without a case-specific mock, skip live LLM
            # unless the caller supplies a provider that understands each case.
            llm_pred = _llm_outcomes(text, provider, model=model)
            llm_scores.append({"id": case["id"], **score_case(case, llm_pred)})

    def _aggregate(scores: list[dict[str, Any]]) -> dict[str, Any]:
        if not scores:
            return {"status": "NOT_RUN"}
        n = len(scores)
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

    return {
        "dataset_version": payload.get("dataset_version"),
        "rule_based": _aggregate(rule_scores),
        "llm": _aggregate(llm_scores) if run_llm else {"status": "NOT_RUN"},
    }


def build_mock_response_from_ground_truth(case: dict[str, Any]) -> dict[str, Any]:
    """Helper for tests: synthesize a schema-valid LLM payload from labels."""
    gt = case.get("ground_truth") or {}
    missing = set(case.get("expected_missing_fields") or [])
    ambiguous = set(case.get("expected_ambiguous_fields") or [])
    evidence = case.get("evidence") or {}
    out: dict[str, Any] = {}
    for field in FIELD_NAMES:
        if field in ambiguous:
            out[field] = {
                "status": "ambiguous",
                "value": None,
                "page_number": None,
                "evidence_quote": None,
            }
        elif field in missing or field not in gt:
            out[field] = {
                "status": "missing",
                "value": None,
                "page_number": None,
                "evidence_quote": None,
            }
        else:
            ev = evidence.get(field) or {"page_number": 1, "quote": gt[field]}
            out[field] = {
                "status": "extracted",
                "value": gt[field],
                "page_number": ev.get("page_number", 1),
                "evidence_quote": ev.get("quote", gt[field]),
            }
    # Validate shape
    LlmSupplierExtraction.model_validate(out)
    return out
