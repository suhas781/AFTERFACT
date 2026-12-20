"""Bitemporal assertion queries."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from afterfact.db.models import ClaimAssertion
from afterfact.temporal.ranges import ensure_aware_utc


def assertions_as_of_statement(
    valid_at: datetime, known_at: datetime
) -> Select[tuple[ClaimAssertion]]:
    """SQL statement selecting assertions visible at (valid_at, known_at)."""
    valid = ensure_aware_utc(valid_at)
    known = ensure_aware_utc(known_at)
    return (
        select(ClaimAssertion)
        .where(ClaimAssertion.valid_during.contains(valid))
        .where(ClaimAssertion.recorded_during.contains(known))
        .order_by(ClaimAssertion.subject_key, ClaimAssertion.predicate, ClaimAssertion.created_at)
    )


def get_assertions_as_of(
    session: Session,
    valid_at: datetime,
    known_at: datetime,
    *,
    subject_key: str | None = None,
    assertion_series_id: UUID | None = None,
) -> list[ClaimAssertion]:
    """Return assertions where valid_during @> valid_at AND recorded_during @> known_at."""
    stmt = assertions_as_of_statement(valid_at, known_at)
    if subject_key is not None:
        stmt = stmt.where(ClaimAssertion.subject_key == subject_key)
    if assertion_series_id is not None:
        stmt = stmt.where(ClaimAssertion.assertion_series_id == assertion_series_id)
    return list(session.scalars(stmt).all())
