"""Pydantic request/response models for the source registry."""

from __future__ import annotations

import re
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class SourceType(StrEnum):
    PDF = "pdf"
    XLSX = "xlsx"
    EMAIL = "email"
    API_RECORD = "api_record"
    OTHER = "other"


class SourceDocumentCreate(BaseModel):
    source_type: SourceType
    display_name: str = Field(min_length=1)
    external_reference: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("display_name")
    @classmethod
    def display_name_not_blank(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            msg = "display_name must be non-empty"
            raise ValueError(msg)
        return trimmed


class SourceVersionCreate(BaseModel):
    version_number: int = Field(gt=0)
    content_sha256: str
    media_type: str = Field(min_length=1)
    byte_size: int = Field(ge=0)
    storage_uri: str | None = None
    source_issued_at: datetime | None = None
    received_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("content_sha256")
    @classmethod
    def validate_sha256(cls, value: str) -> str:
        normalised = value.lower()
        if not SHA256_RE.fullmatch(normalised):
            msg = "content_sha256 must be a 64-character lowercase hexadecimal SHA-256 digest"
            raise ValueError(msg)
        return normalised

    @field_validator("media_type")
    @classmethod
    def media_type_not_blank(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            msg = "media_type must be non-empty"
            raise ValueError(msg)
        return trimmed

    @field_validator("received_at", "source_issued_at")
    @classmethod
    def require_timezone(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            msg = "timestamps must be timezone-aware"
            raise ValueError(msg)
        return value


class SourceVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_document_id: UUID
    version_number: int
    content_sha256: str
    media_type: str
    byte_size: int
    storage_uri: str | None
    source_issued_at: datetime | None
    received_at: datetime
    recorded_at: datetime
    metadata: dict[str, Any] = Field(validation_alias="metadata_")


class SourceDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_type: SourceType
    display_name: str
    external_reference: str | None
    metadata: dict[str, Any] = Field(validation_alias="metadata_")
    created_at: datetime
    updated_at: datetime
    versions: list[SourceVersionRead] = Field(default_factory=list)
