"""Decision API request/response models."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from afterfact.policies.schemas import DecisionOutcome, DecisionType


class DecisionCreateRequest(BaseModel):
    """Caller supplies context; the server calculates the outcome."""

    decision_key: str = Field(min_length=1)
    subject_key: str = Field(min_length=1)
    decision_type: DecisionType = DecisionType.SUPPLIER_BANK_REFERENCE_CHANGE
    valid_at: datetime
    known_at: datetime
    policy_version_id: UUID
    previous_assertion_id: UUID | None = None
    proposed_assertion_id: UUID | None = None
    independent_verification_assertion_id: UUID | None = None

    @field_validator("decision_key", "subject_key")
    @classmethod
    def non_blank(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            msg = "must be non-empty"
            raise ValueError(msg)
        return trimmed

    @field_validator("valid_at", "known_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            msg = "timestamps must be timezone-aware"
            raise ValueError(msg)
        return value


class DecisionEvidenceRead(BaseModel):
    assertion_id: UUID
    source_version_id: UUID
    evidence_role: str
    evidence_order: int
    predicate: str | None = None
    object_value: dict[str, Any] | None = None


class DecisionSummary(BaseModel):
    id: UUID
    decision_key: str
    subject_key: str
    decision_type: str
    outcome: DecisionOutcome
    valid_at: datetime
    known_at: datetime
    policy_version_id: UUID
    decision_engine_version: str
    decided_at: datetime
    recorded_at: datetime


class DecisionDetail(DecisionSummary):
    policy_content_hash: str
    snapshot_sha256: str
    snapshot_schema_version: str
    rule_results: dict[str, Any]
    evidence: list[DecisionEvidenceRead]
    application_version: str | None = None
    git_commit: str | None = None


class ReconstructionResponse(BaseModel):
    decision_id: UUID
    integrity_ok: bool
    stored_snapshot_sha256: str
    recomputed_snapshot_sha256: str
    historical_decision: DecisionDetail
    snapshot_content: dict[str, Any]
    note: str = (
        "Historical reconstruction from immutable snapshot; "
        "not a newly calculated decision against current state."
    )


class ReplayResponse(BaseModel):
    decision_id: UUID
    status: str
    original_outcome: str | None = None
    replayed_outcome: str | None = None
    matches_original: bool | None = None
    detail: str
    original_decision_preserved: bool = True
