"""Deterministic rule-based extractor for synthetic supplier PDFs."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from afterfact.ingestion.pdf import ExtractedPage, find_span, sha256_text
from afterfact.temporal.ranges import closed_open_range, ensure_aware_utc

RULE_EXTRACTOR_NAME = "rule_based_supplier_v1"
RULE_EXTRACTOR_VERSION = "1.0.0"

# Explicit key-value patterns for the synthetic supplier document format.
FIELD_RULES: dict[str, re.Pattern[str]] = {
    "supplier_id": re.compile(r"(?im)^\s*Supplier\s+ID\s*:\s*(SUP-\d+)\s*$"),
    "bank_reference": re.compile(r"(?im)^\s*Bank\s+Reference\s*:\s*(BANK-REF-[A-Z0-9-]+)\s*$"),
    # Capture any residual token; timestamp validity is checked separately.
    "effective_at": re.compile(r"(?im)^\s*Effective\s+At\s*:\s*(\S+)\s*$"),
    "independent_verification": re.compile(
        r"(?im)^\s*Independent\s+Verification\s*:\s*(YES|NO)\s*$"
    ),
}

PREDICATE_MAP = {
    "supplier_id": "supplier_id",
    "bank_reference": "bank_reference",
    "effective_at": "effective_at",
    "independent_verification": "bank_reference_independent_verification",
}


@dataclass
class FieldMatch:
    field_name: str
    raw_value: str
    page_number: int
    char_start: int
    char_end: int
    matched_text: str
    rule_id: str


@dataclass
class RuleExtractionOutcome:
    status: str
    missing_fields: list[str] = field(default_factory=list)
    duplicate_fields: list[str] = field(default_factory=list)
    conflicting_fields: list[str] = field(default_factory=list)
    malformed_fields: list[str] = field(default_factory=list)
    matches: list[FieldMatch] = field(default_factory=list)
    candidates: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


def _parse_effective_at(raw: str) -> datetime | None:
    try:
        if raw.endswith("Z"):
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        else:
            parsed = datetime.fromisoformat(raw)
        return ensure_aware_utc(parsed)
    except ValueError:
        return None


def extract_rule_candidates(
    pages: list[ExtractedPage],
    *,
    source_version_id: UUID,
    extraction_id: UUID,
) -> RuleExtractionOutcome:
    """
    Apply deterministic regex rules. Never invent missing values.

    Prompt-injection-like text is treated as ordinary page text and ignored
    unless it matches an explicit field pattern.
    """
    matches_by_field: dict[str, list[FieldMatch]] = {name: [] for name in FIELD_RULES}
    for page in pages:
        for field_name, pattern in FIELD_RULES.items():
            for match in pattern.finditer(page.page_text):
                raw = match.group(1).strip()
                matched_text = match.group(0).strip()
                span = find_span(page.page_text, matched_text)
                if span is None:
                    start, end = match.start(), match.end()
                else:
                    start, end = span
                matches_by_field[field_name].append(
                    FieldMatch(
                        field_name=field_name,
                        raw_value=raw,
                        page_number=page.page_number,
                        char_start=start,
                        char_end=end,
                        matched_text=matched_text,
                        rule_id=f"{RULE_EXTRACTOR_NAME}:{field_name}",
                    )
                )

    missing: list[str] = []
    duplicates: list[str] = []
    conflicts: list[str] = []
    malformed: list[str] = []
    chosen: dict[str, FieldMatch] = {}

    for field_name, found in matches_by_field.items():
        if not found:
            missing.append(field_name)
            continue
        values = {item.raw_value for item in found}
        if len(found) > 1 and len(values) == 1:
            duplicates.append(field_name)
            chosen[field_name] = found[0]
        elif len(values) > 1:
            conflicts.append(field_name)
        else:
            chosen[field_name] = found[0]

    effective_at: datetime | None = None
    if "effective_at" in chosen:
        effective_at = _parse_effective_at(chosen["effective_at"].raw_value)
        if effective_at is None:
            malformed.append("effective_at")
            chosen.pop("effective_at", None)
            if "effective_at" not in missing:
                # Treat as missing for candidate construction.
                pass

    if effective_at is None:
        # Candidates that need a valid interval cannot invent one.
        valid_from = datetime(1970, 1, 1, tzinfo=UTC)
        valid_range = closed_open_range(valid_from, None)
        interval_known = False
    else:
        valid_range = closed_open_range(effective_at, None)
        interval_known = True

    supplier_id = chosen["supplier_id"].raw_value if "supplier_id" in chosen else None
    subject_key = f"supplier:{supplier_id}" if supplier_id else "supplier:unknown"

    candidates: list[dict[str, Any]] = []

    def _candidate(
        field_name: str,
        predicate: str,
        object_value: dict[str, Any],
        match: FieldMatch,
    ) -> dict[str, Any]:
        matched_hash = hashlib.sha256(match.matched_text.encode("utf-8")).hexdigest()
        return {
            "subject_key": (
                subject_key if field_name != "supplier_id" else f"supplier:{match.raw_value}"
            ),
            "predicate": predicate,
            "object_value": object_value,
            "valid_during": valid_range,
            "source_locator": {
                "source_version_id": str(source_version_id),
                "extraction_id": str(extraction_id),
                "page_number": match.page_number,
                "char_start": match.char_start,
                "char_end": match.char_end,
                "matched_text_sha256": matched_hash,
                "rule_id": match.rule_id,
                "interval_from_effective_at": interval_known,
            },
            "extraction_method": "rule_based",
        }

    if "supplier_id" in chosen:
        match = chosen["supplier_id"]
        candidates.append(
            _candidate(
                "supplier_id",
                PREDICATE_MAP["supplier_id"],
                {"value": match.raw_value},
                match,
            )
        )
    if "bank_reference" in chosen and interval_known:
        match = chosen["bank_reference"]
        candidates.append(
            _candidate(
                "bank_reference",
                PREDICATE_MAP["bank_reference"],
                {"value": match.raw_value},
                match,
            )
        )
    if "independent_verification" in chosen and interval_known:
        match = chosen["independent_verification"]
        # Preserve YES/NO; decision engine compares bank values separately.
        candidates.append(
            _candidate(
                "independent_verification",
                PREDICATE_MAP["independent_verification"],
                {"value": match.raw_value, "verified": match.raw_value.upper() == "YES"},
                match,
            )
        )
    # effective_at itself is encoded as valid_during; optional explicit candidate:
    if "effective_at" in chosen and interval_known:
        match = chosen["effective_at"]
        candidates.append(
            _candidate(
                "effective_at",
                PREDICATE_MAP["effective_at"],
                {"value": match.raw_value, "instant": effective_at.isoformat()},
                match,
            )
        )

    ambiguous = bool(conflicts) or bool(duplicates)
    if conflicts or malformed:
        status = "succeeded_with_ambiguity"
    elif missing and not candidates:
        status = "succeeded"
    elif ambiguous:
        status = "succeeded_with_ambiguity"
    else:
        status = "succeeded"

    all_matches = [m for group in matches_by_field.values() for m in group]
    return RuleExtractionOutcome(
        status=status,
        missing_fields=missing,
        duplicate_fields=duplicates,
        conflicting_fields=conflicts,
        malformed_fields=malformed,
        matches=all_matches,
        candidates=candidates,
        metadata={
            "extractor": RULE_EXTRACTOR_NAME,
            "extractor_version": RULE_EXTRACTOR_VERSION,
            "missing_fields": missing,
            "duplicate_fields": duplicates,
            "conflicting_fields": conflicts,
            "malformed_fields": malformed,
            "page_text_sha256": {str(page.page_number): page.page_sha256 for page in pages},
            "combined_text_sample_sha256": sha256_text("\n".join(page.page_text for page in pages)),
        },
    )
