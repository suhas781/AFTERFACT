"""Shared evaluation contract for all three ATIB approaches."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator  # field_validator used by RagAdjudicationResponse


class ImpactLabel(StrEnum):
    """Classification vocabulary shared by GT, baselines, and metrics."""

    UNAFFECTED = "unaffected"
    INFORMATIONAL = "informational"
    REVIEW_SUGGESTED = "review_suggested"
    REASSESSMENT_REQUIRED = "reassessment_required"
    BLOCKED_PENDING_VERIFICATION = "blocked_pending_verification"


AFFECTED_LABELS = frozenset(
    {
        ImpactLabel.INFORMATIONAL,
        ImpactLabel.REVIEW_SUGGESTED,
        ImpactLabel.REASSESSMENT_REQUIRED,
        ImpactLabel.BLOCKED_PENDING_VERIFICATION,
    }
)


class DecisionAssessment(BaseModel):
    """One approach's judgement for one candidate decision."""

    scenario_id: str
    decision_id: str
    predicted_classification: ImpactLabel
    predicted_impacted: bool
    reason_codes: list[str] = Field(default_factory=list)
    evidence_references: list[str] = Field(default_factory=list)
    execution_metadata: dict[str, Any] = Field(default_factory=dict)
    failure: str | None = None


class ScenarioResult(BaseModel):
    scenario_id: str
    approach: str
    assessments: list[DecisionAssessment]
    latency_ms: float
    cost_usd: float | None = None
    failure: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class GroundTruthAssessment(BaseModel):
    decision_id: str
    expected_classification: ImpactLabel
    expected_impacted: bool
    reason_codes: list[str]
    dependency_relationship: str
    supporting_evidence_ids: list[str]
    explanation: str


class GroundTruthRecord(BaseModel):
    scenario_id: str
    assessments: list[GroundTruthAssessment]


class RagAdjudicationItem(BaseModel):
    decision_id: str
    classification: ImpactLabel
    reason_codes: list[str] = Field(default_factory=list)
    supporting_evidence_references: list[str] = Field(default_factory=list)


class RagAdjudicationResponse(BaseModel):
    """Strict structured output for RAG adjudication (exactly five items)."""

    assessments: list[RagAdjudicationItem]

    @field_validator("assessments")
    @classmethod
    def exactly_five(cls, value: list[RagAdjudicationItem]) -> list[RagAdjudicationItem]:
        if len(value) != 5:
            msg = f"expected exactly 5 assessments, got {len(value)}"
            raise ValueError(msg)
        ids = [item.decision_id for item in value]
        if len(set(ids)) != 5:
            msg = "duplicate decision_id in adjudication response"
            raise ValueError(msg)
        return value


class ExecutionCost(BaseModel):
    provider: str | None = None
    model: str | None = None
    embedding_model: str | None = None
    prompt_version: str | None = None
    embedding_tokens: int | None = None
    llm_input_tokens: int | None = None
    llm_output_tokens: int | None = None
    total_tokens: int | None = None
    cost_usd: float | None = None
    cost_calculation: str | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    latency_ms: float | None = None


def impacted_from_label(label: ImpactLabel | str) -> bool:
    value = label.value if isinstance(label, ImpactLabel) else label
    return value != ImpactLabel.UNAFFECTED.value


def parse_uuid(value: str | UUID) -> UUID:
    return value if isinstance(value, UUID) else UUID(str(value))
