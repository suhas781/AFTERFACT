"""Pydantic models for policy configuration and API payloads."""

from __future__ import annotations

import re
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

RULE_INDEPENDENT_BANK_CHANGE = "require_independent_bank_change_verification"


class PolicyContent(BaseModel):
    """Deterministic policy configuration stored in policy_versions.policy_content."""

    rule_id: Literal["require_independent_bank_change_verification"]
    rule_version: str = Field(min_length=1)
    bank_predicate: str = Field(default="bank_reference", min_length=1)
    independent_verification_predicate: str = Field(
        default="bank_reference_independent_verification", min_length=1
    )
    notes: str | None = None


class PolicyDocumentCreate(BaseModel):
    policy_key: str = Field(min_length=1)
    title: str = Field(min_length=1)

    @field_validator("policy_key", "title")
    @classmethod
    def non_blank(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            msg = "must be non-empty"
            raise ValueError(msg)
        return trimmed


class PolicyVersionCreate(BaseModel):
    version_number: int = Field(gt=0)
    policy_content: PolicyContent
    effective_from: datetime
    effective_to: datetime | None = None

    @field_validator("effective_from", "effective_to")
    @classmethod
    def require_timezone(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            msg = "timestamps must be timezone-aware"
            raise ValueError(msg)
        return value


class PolicyVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    policy_document_id: UUID
    version_number: int
    content_sha256: str
    policy_content: dict[str, Any]
    recorded_at: datetime
    created_at: datetime


class PolicyDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    policy_key: str
    title: str
    created_at: datetime
    updated_at: datetime
    versions: list[PolicyVersionRead] = Field(default_factory=list)


class DecisionOutcome(StrEnum):
    PASS = "PASS"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class DecisionType(StrEnum):
    SUPPLIER_BANK_REFERENCE_CHANGE = "supplier_bank_reference_change"
    SUPPLIER_ONBOARDING = "supplier_onboarding"
