"""HTTP route for the read-only evidence timeline."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from afterfact.db.session import get_db
from afterfact.timeline.schemas import TimelineResponse
from afterfact.timeline.service import build_timeline

router = APIRouter(tags=["timeline"])


@router.get("/api/v1/timeline", response_model=TimelineResponse)
def get_timeline(
    subject: str | None = Query(
        default=None, description="Substring match on subject_key where applicable"
    ),
    recorded_from: datetime | None = Query(
        default=None, description="Inclusive lower bound on recorded_at / sort time (UTC)"
    ),
    recorded_to: datetime | None = Query(
        default=None,
        description="Exclusive upper bound on recorded_at / sort time (UTC)",
    ),
    limit: int = Query(default=200, ge=1, le=500),
    session: Session = Depends(get_db),
) -> TimelineResponse:
    return build_timeline(
        session,
        subject=subject,
        recorded_from=recorded_from,
        recorded_to=recorded_to,
        limit=limit,
    )
