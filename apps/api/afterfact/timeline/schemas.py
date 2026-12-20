"""Timeline aggregation API schemas (read-only)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class TimelineEvent(BaseModel):
    """One chronological investigation event.

    Temporal fields are kept distinct:
    - recorded_at: when AFTERFACT recorded the event
    - valid_from / valid_to: real-world validity (closed-open when an interval)
    - decision_at: when a decision was decided (not valid time)
    - received_at: when a source version was received (not effective/valid time)
    """

    id: str
    event_type: str
    title: str
    subject_key: str | None = None
    recorded_at: datetime | None = None
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    decision_at: datetime | None = None
    received_at: datetime | None = None
    sort_at: datetime
    related_decision_id: UUID | None = None
    related_entity_id: UUID | None = None
    summary: dict[str, Any] = Field(default_factory=dict)


class TimelineResponse(BaseModel):
    events: list[TimelineEvent]
    total: int
    filters: dict[str, Any]
