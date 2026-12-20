"""Deterministic evidence-quote verification against stored page text."""

from __future__ import annotations

import hashlib
from typing import Any

from afterfact.ingestion.pdf import ExtractedPage, find_span, normalise_text
from afterfact.llm_extraction.schemas import EvidenceCheckResult, FieldExtraction, FieldStatus


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def verify_field_evidence(
    field_name: str,
    field: FieldExtraction,
    pages_by_number: dict[int, ExtractedPage],
) -> EvidenceCheckResult:
    """
    Server-side span verification. Never trusts LLM-supplied offsets.

    Exact matching after the same normalisation used by PDF extraction.
    """
    if field.status == FieldStatus.MISSING:
        return EvidenceCheckResult(
            field_name=field_name,
            status=FieldStatus.MISSING,
            verification="ok_missing",
            reason_codes=["missing_declared"],
        )
    if field.status == FieldStatus.AMBIGUOUS:
        return EvidenceCheckResult(
            field_name=field_name,
            status=FieldStatus.AMBIGUOUS,
            value=field.value,
            page_number=field.page_number,
            evidence_quote=field.evidence_quote,
            verification="ok_ambiguous",
            reason_codes=["ambiguous_declared"],
        )
    if field.status == FieldStatus.INVALID:
        return EvidenceCheckResult(
            field_name=field_name,
            status=FieldStatus.INVALID,
            value=field.value,
            page_number=field.page_number,
            evidence_quote=field.evidence_quote,
            verification="ok_invalid_declared",
            reason_codes=["invalid_declared"],
        )

    # EXTRACTED — must verify quote and value support.
    reasons: list[str] = []
    if field.page_number is None or field.page_number not in pages_by_number:
        reasons.append("page_not_found")
        return EvidenceCheckResult(
            field_name=field_name,
            status=FieldStatus.INVALID,
            value=field.value,
            page_number=field.page_number,
            evidence_quote=field.evidence_quote,
            verification="failed",
            reason_codes=reasons,
        )

    page = pages_by_number[field.page_number]
    quote = field.evidence_quote or ""
    if not quote.strip():
        reasons.append("empty_evidence_quote")
        return EvidenceCheckResult(
            field_name=field_name,
            status=FieldStatus.INVALID,
            value=field.value,
            page_number=field.page_number,
            evidence_quote=field.evidence_quote,
            verification="failed",
            reason_codes=reasons,
        )

    normalised_quote = normalise_text(quote)
    span = find_span(page.page_text, normalised_quote)
    if span is None:
        # Try raw quote against page text as stored.
        span = find_span(page.page_text, quote)
    if span is None:
        reasons.append("quote_not_in_page_text")
        return EvidenceCheckResult(
            field_name=field_name,
            status=FieldStatus.INVALID,
            value=field.value,
            page_number=field.page_number,
            evidence_quote=field.evidence_quote,
            verification="failed",
            reason_codes=reasons,
        )

    start, end = span
    # Detect duplicate occurrences → ambiguous unless unique.
    occurrences = page.page_text.count(normalised_quote)
    if occurrences == 0:
        occurrences = page.page_text.count(quote)
    if occurrences > 1:
        reasons.append("duplicate_quote_occurrences")
        return EvidenceCheckResult(
            field_name=field_name,
            status=FieldStatus.AMBIGUOUS,
            value=field.value,
            page_number=field.page_number,
            evidence_quote=field.evidence_quote,
            char_start=start,
            char_end=end,
            matched_text_sha256=_sha(normalised_quote),
            verification="ambiguous_duplicate_quote",
            reason_codes=reasons,
        )

    value = (field.value or "").strip()
    if value and value not in quote and value not in normalised_quote:
        reasons.append("value_not_supported_by_quote")
        return EvidenceCheckResult(
            field_name=field_name,
            status=FieldStatus.INVALID,
            value=field.value,
            page_number=field.page_number,
            evidence_quote=field.evidence_quote,
            char_start=start,
            char_end=end,
            matched_text_sha256=_sha(normalised_quote),
            verification="failed",
            reason_codes=reasons,
        )

    return EvidenceCheckResult(
        field_name=field_name,
        status=FieldStatus.EXTRACTED,
        value=field.value,
        page_number=field.page_number,
        evidence_quote=field.evidence_quote,
        char_start=start,
        char_end=end,
        matched_text_sha256=_sha(normalised_quote),
        verification="verified",
        reason_codes=["span_verified"],
    )


def pages_from_orm(pages: list[Any]) -> dict[int, ExtractedPage]:
    result: dict[int, ExtractedPage] = {}
    for page in pages:
        result[int(page.page_number)] = ExtractedPage(
            page_number=int(page.page_number),
            page_text=page.page_text,
            character_count=int(page.character_count),
            page_sha256=page.page_sha256,
        )
    return result
