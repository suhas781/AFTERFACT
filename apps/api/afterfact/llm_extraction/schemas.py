"""Pydantic schemas for structured LLM extraction I/O."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class FieldStatus(StrEnum):
    EXTRACTED = "extracted"
    MISSING = "missing"
    AMBIGUOUS = "ambiguous"
    INVALID = "invalid"


class FieldExtraction(BaseModel):
    status: FieldStatus
    value: str | None = None
    page_number: int | None = Field(default=None, gt=0)
    evidence_quote: str | None = None

    @model_validator(mode="after")
    def validate_status_payload(self) -> FieldExtraction:
        if self.status == FieldStatus.EXTRACTED:
            if not self.value or not self.evidence_quote or self.page_number is None:
                msg = "extracted fields require value, page_number, and evidence_quote"
                raise ValueError(msg)
        if self.status in {FieldStatus.MISSING, FieldStatus.AMBIGUOUS}:
            # Value may be present for ambiguous (conflicting), but not required.
            pass
        return self


class LlmSupplierExtraction(BaseModel):
    """Strict structured output for the four supplier fields."""

    supplier_id: FieldExtraction
    bank_reference: FieldExtraction
    effective_at: FieldExtraction
    independent_verification: FieldExtraction


class EvidenceCheckResult(BaseModel):
    field_name: str
    status: FieldStatus
    value: str | None = None
    page_number: int | None = None
    evidence_quote: str | None = None
    char_start: int | None = None
    char_end: int | None = None
    matched_text_sha256: str | None = None
    verification: str
    reason_codes: list[str] = Field(default_factory=list)


class LlmExtractionRunRead(BaseModel):
    id: UUID
    source_version_id: UUID
    source_extraction_id: UUID
    llm_extraction_id: UUID | None
    provider: str
    model_name: str
    prompt_version: str
    output_schema_version: str
    status: str
    started_at: datetime
    completed_at: datetime
    latency_ms: float
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    estimated_cost_usd: Decimal | None
    error_code: str | None
    field_results: dict[str, Any]
    metadata: dict[str, Any]
    candidate_ids: list[UUID] = Field(default_factory=list)


class LlmExtractionResponse(BaseModel):
    run: LlmExtractionRunRead
    candidate_count: int
    evidence_checks: list[EvidenceCheckResult]
