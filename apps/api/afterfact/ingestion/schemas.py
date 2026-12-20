"""Pydantic schemas for upload, extraction, and candidate review."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReviewDecision(StrEnum):
    ACCEPT = "accept"
    REJECT = "reject"


class UploadResponse(BaseModel):
    source_id: UUID
    source_version_id: UUID
    version_number: int
    content_sha256: str
    media_type: str
    byte_size: int
    storage_key: str
    received_at: datetime
    recorded_at: datetime
    extraction_id: UUID
    extraction_status: str
    page_count: int
    candidate_count: int
    idempotent_replay: bool = False
    notes: list[str] = Field(default_factory=list)


class CandidateReviewRequest(BaseModel):
    decision: ReviewDecision
    reviewer_reference: str | None = None


class CandidateReviewResponse(BaseModel):
    candidate_id: UUID
    decision: ReviewDecision
    reviewer_reference: str | None
    assertion_id: UUID | None
    created_at: datetime


class ExtractionPageRead(BaseModel):
    page_number: int
    page_text: str
    character_count: int
    page_sha256: str


class ExtractionCandidateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    subject_key: str
    predicate: str
    object_value: dict[str, Any]
    valid_during_lower: datetime | None = None
    valid_during_upper: datetime | None = None
    source_locator: dict[str, Any]
    extraction_method: str
    review_status: str
    assertion_id: UUID | None = None


class SourceVersionExtractionRead(BaseModel):
    source_version_id: UUID
    version_number: int
    content_sha256: str
    media_type: str
    byte_size: int
    storage_key: str | None
    extraction_id: UUID
    extractor_name: str
    extractor_version: str
    status: str
    page_count: int
    total_character_count: int
    extracted_text_sha256: str | None
    error_code: str | None
    metadata: dict[str, Any]
    pages: list[ExtractionPageRead]
    candidates: list[ExtractionCandidateRead]
