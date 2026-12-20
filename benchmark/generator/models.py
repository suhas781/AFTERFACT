"""Pydantic models for ATIB-100 scenario records."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

CategoryId = Literal[
    "direct_assertion_correction",
    "valid_time_non_overlap",
    "late_arriving_evidence",
    "unused_or_unrelated_evidence",
    "conflicting_sources",
    "supersession_retraction_expiry",
    "future_only_policy_changes",
    "retrospective_policy_changes",
    "multi_decision_impact",
    "temporal_boundaries_incomplete",
]

CATEGORIES: tuple[CategoryId, ...] = (
    "direct_assertion_correction",
    "valid_time_non_overlap",
    "late_arriving_evidence",
    "unused_or_unrelated_evidence",
    "conflicting_sources",
    "supersession_retraction_expiry",
    "future_only_policy_changes",
    "retrospective_policy_changes",
    "multi_decision_impact",
    "temporal_boundaries_incomplete",
)

CATEGORY_TITLES: dict[CategoryId, str] = {
    "direct_assertion_correction": "Direct assertion correction",
    "valid_time_non_overlap": "Valid-time non-overlap",
    "late_arriving_evidence": "Late-arriving evidence",
    "unused_or_unrelated_evidence": "Unused or unrelated evidence",
    "conflicting_sources": "Conflicting sources",
    "supersession_retraction_expiry": "Supersession, retraction and expiry",
    "future_only_policy_changes": "Future-only policy changes",
    "retrospective_policy_changes": "Retrospective policy changes",
    "multi_decision_impact": "Multi-decision impact",
    "temporal_boundaries_incomplete": "Temporal boundaries and incomplete evidence",
}


class SourceRecord(BaseModel):
    source_id: str
    source_version_id: str
    display_name: str
    received_at: datetime
    content_text: str
    content_sha256: str


class AssertionRecord(BaseModel):
    assertion_id: str
    assertion_series_id: str
    version_number: int
    source_version_id: str
    subject_key: str
    predicate: str
    object_value: dict[str, Any]
    valid_from: datetime
    valid_to: datetime | None
    recorded_at: datetime
    recorded_to: datetime | None = None
    status: Literal["active", "superseded", "retracted"] = "active"
    supersedes_assertion_id: str | None = None


class PolicyRecord(BaseModel):
    policy_document_id: str
    policy_version_id: str
    version_number: int
    effective_from: datetime
    effective_to: datetime | None
    recorded_at: datetime
    content: dict[str, Any]


class DecisionRecord(BaseModel):
    decision_id: str
    decision_key: str
    subject_key: str
    valid_at: datetime
    known_at: datetime
    decision_time: datetime
    policy_version_id: str
    evidence_assertion_ids: list[str]
    outcome: str
    snapshot_hash: str


class ChangedFactEvent(BaseModel):
    trigger_type: str
    description: str
    trigger_assertion_id: str | None = None
    related_assertion_id: str | None = None
    trigger_policy_version_id: str | None = None
    subject_key: str | None = None
    predicate: str | None = None


class Scenario(BaseModel):
    scenario_id: str
    category: CategoryId
    description: str
    construction_rule: str
    analysis_timestamp: datetime
    sources: list[SourceRecord]
    assertions: list[AssertionRecord]
    policies: list[PolicyRecord]
    decisions: list[DecisionRecord]
    changed_fact: ChangedFactEvent
    candidate_decision_ids: list[str] = Field(min_length=5, max_length=5)

    @field_validator("candidate_decision_ids")
    @classmethod
    def five_unique(cls, value: list[str]) -> list[str]:
        if len(value) != 5 or len(set(value)) != 5:
            msg = "candidate_decision_ids must be five unique IDs"
            raise ValueError(msg)
        return value

    @field_validator("analysis_timestamp", mode="before")
    @classmethod
    def require_tz(cls, value: Any) -> Any:
        if isinstance(value, datetime) and (
            value.tzinfo is None or value.tzinfo.utcoffset(value) is None
        ):
            msg = "timestamps must be timezone-aware"
            raise ValueError(msg)
        return value
