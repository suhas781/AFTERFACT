"""Impact analysis and impact-case API schemas."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class TriggerType(StrEnum):
    ASSERTION_CORRECTION = "assertion_correction"
    ASSERTION_SUPERSESSION = "assertion_supersession"
    ASSERTION_RETRACTION = "assertion_retraction"
    CONFLICTING_ASSERTION = "conflicting_assertion"
    POLICY_VERSION_CHANGE = "policy_version_change"


class ImpactClassification(StrEnum):
    UNAFFECTED = "unaffected"
    INFORMATIONAL = "informational"
    REVIEW_SUGGESTED = "review_suggested"
    REASSESSMENT_REQUIRED = "reassessment_required"
    BLOCKED_PENDING_VERIFICATION = "blocked_pending_verification"


class ImpactCaseEventType(StrEnum):
    OPENED = "opened"
    REVIEW_STARTED = "review_started"
    REASSESSMENT_REQUESTED = "reassessment_requested"
    DISMISSED = "dismissed"
    RESOLVED = "resolved"


class ImpactAnalysisRequest(BaseModel):
    trigger_type: TriggerType
    trigger_assertion_id: UUID | None = None
    trigger_policy_version_id: UUID | None = None
    related_assertion_id: UUID | None = None
    """For correction/supersession: the prior assertion that decisions may have used."""

    @model_validator(mode="after")
    def validate_trigger_refs(self) -> ImpactAnalysisRequest:
        assertion_triggers = {
            TriggerType.ASSERTION_CORRECTION,
            TriggerType.ASSERTION_SUPERSESSION,
            TriggerType.ASSERTION_RETRACTION,
            TriggerType.CONFLICTING_ASSERTION,
        }
        if self.trigger_type in assertion_triggers:
            if self.trigger_assertion_id is None or self.trigger_policy_version_id is not None:
                msg = "assertion triggers require trigger_assertion_id only"
                raise ValueError(msg)
        elif self.trigger_type == TriggerType.POLICY_VERSION_CHANGE:
            if self.trigger_policy_version_id is None or self.trigger_assertion_id is not None:
                msg = "policy triggers require trigger_policy_version_id only"
                raise ValueError(msg)
        return self


class ImpactCaseSummary(BaseModel):
    id: UUID
    decision_record_id: UUID
    trigger_type: TriggerType
    classification: ImpactClassification
    reason_codes: list[str]
    created_at: datetime
    status: str


class ImpactAnalysisResponse(BaseModel):
    analysis_id: UUID
    trigger_type: TriggerType
    trigger_assertion_id: UUID | None
    trigger_policy_version_id: UUID | None
    candidate_count: int
    classification_counts: dict[str, int]
    created_impact_case_ids: list[UUID]
    skipped_duplicate_fingerprints: list[str]
    cases: list[ImpactCaseSummary]
    elapsed_ms: float
    notes: list[str] = Field(default_factory=list)


class ImpactCaseEventCreate(BaseModel):
    event_type: ImpactCaseEventType
    actor_type: str = "human"
    actor_reference: str | None = None
    event_payload: dict[str, Any] = Field(default_factory=dict)


class ImpactCaseEventRead(BaseModel):
    id: UUID
    event_type: str
    actor_type: str
    actor_reference: str | None
    event_payload: dict[str, Any]
    created_at: datetime


class ImpactCaseDetail(BaseModel):
    id: UUID
    decision_record_id: UUID
    trigger_type: TriggerType
    trigger_assertion_id: UUID | None
    trigger_policy_version_id: UUID | None
    classification: ImpactClassification
    reason_codes: list[str]
    dependency_path: list[dict[str, Any]]
    original_decision_hash: str
    dedupe_fingerprint: str
    created_at: datetime
    status: str
    events: list[ImpactCaseEventRead]
