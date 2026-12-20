"""Atomic claim-assertion versioning within a single transaction."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from afterfact.db.models import ClaimAssertion, ClaimAssertionEvent
from afterfact.temporal.ranges import closed_open_range, ensure_aware_utc


@dataclass(frozen=True)
class AssertionCreate:
    """Payload for inserting a new assertion version (or first version)."""

    assertion_series_id: UUID
    version_number: int
    source_version_id: UUID
    subject_key: str
    predicate: str
    object_value: dict[str, Any]
    valid_from: datetime
    valid_to: datetime | None
    source_locator: dict[str, Any]
    assertion_origin: str
    actor_type: str = "system"
    actor_reference: str | None = None
    event_payload: dict[str, Any] | None = None


@dataclass(frozen=True)
class SupersedeResult:
    previous: ClaimAssertion
    successor: ClaimAssertion
    transaction_time: datetime


def fetch_transaction_timestamp(session: Session) -> datetime:
    """
    Return PostgreSQL `transaction_timestamp()` for the current transaction.

    This is the transaction start time, not the exact physical commit time.
    Prefer the native timestamptz value; do not use `timezone('utc', …)` which
    returns timestamp-without-time-zone and arrives as a naive datetime.
    """
    value = session.scalar(text("SELECT transaction_timestamp()"))
    assert isinstance(value, datetime)
    if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        value = value.replace(tzinfo=UTC)
    return ensure_aware_utc(value)


def create_initial_assertion(session: Session, payload: AssertionCreate) -> ClaimAssertion:
    """Insert the first version of a series with an unbounded recorded_during."""
    txn_time = fetch_transaction_timestamp(session)
    assertion = ClaimAssertion(
        id=uuid4(),
        assertion_series_id=payload.assertion_series_id,
        version_number=payload.version_number,
        source_version_id=payload.source_version_id,
        subject_key=payload.subject_key,
        predicate=payload.predicate,
        object_value=payload.object_value,
        valid_during=closed_open_range(payload.valid_from, payload.valid_to),
        recorded_during=closed_open_range(txn_time, None),
        source_locator=payload.source_locator,
        assertion_origin=payload.assertion_origin,
    )
    session.add(assertion)
    session.flush()
    session.add(
        ClaimAssertionEvent(
            id=uuid4(),
            assertion_id=assertion.id,
            related_assertion_id=None,
            event_type="asserted",
            recorded_at=txn_time,
            actor_type=payload.actor_type,
            actor_reference=payload.actor_reference,
            event_payload=payload.event_payload or {},
        )
    )
    session.flush()
    return assertion


def supersede_assertion(
    session: Session,
    *,
    previous_assertion_id: UUID,
    successor: AssertionCreate,
) -> SupersedeResult:
    """
    Atomically close the previous recorded interval and insert a successor version.

    Steps (single transaction owned by the caller):
    1. Lock previous assertion FOR UPDATE.
    2. Close its recorded_during upper bound to transaction_timestamp().
    3. Insert successor with recorded_during [txn_time, ).
    4. Insert superseded + asserted lifecycle events.
    """
    previous = session.scalar(
        select(ClaimAssertion).where(ClaimAssertion.id == previous_assertion_id).with_for_update()
    )
    if previous is None:
        msg = f"assertion {previous_assertion_id} not found"
        raise LookupError(msg)

    if previous.assertion_series_id != successor.assertion_series_id:
        msg = "successor must share assertion_series_id with the previous version"
        raise ValueError(msg)

    if successor.version_number <= previous.version_number:
        msg = "successor version_number must be greater than the previous version"
        raise ValueError(msg)

    txn_time = fetch_transaction_timestamp(session)

    # Close previous recorded interval exactly once via the controlled UPDATE path.
    previous_lower = previous.recorded_during.lower
    if previous_lower is None:
        msg = "previous recorded_during is missing a lower bound"
        raise ValueError(msg)
    previous.recorded_during = closed_open_range(previous_lower, txn_time)
    session.flush()

    new_assertion = ClaimAssertion(
        id=uuid4(),
        assertion_series_id=successor.assertion_series_id,
        version_number=successor.version_number,
        source_version_id=successor.source_version_id,
        subject_key=successor.subject_key,
        predicate=successor.predicate,
        object_value=successor.object_value,
        valid_during=closed_open_range(successor.valid_from, successor.valid_to),
        recorded_during=closed_open_range(txn_time, None),
        source_locator=successor.source_locator,
        assertion_origin=successor.assertion_origin,
    )
    session.add(new_assertion)
    session.flush()

    session.add(
        ClaimAssertionEvent(
            id=uuid4(),
            assertion_id=previous.id,
            related_assertion_id=new_assertion.id,
            event_type="superseded",
            recorded_at=txn_time,
            actor_type=successor.actor_type,
            actor_reference=successor.actor_reference,
            event_payload=successor.event_payload or {},
        )
    )
    session.add(
        ClaimAssertionEvent(
            id=uuid4(),
            assertion_id=new_assertion.id,
            related_assertion_id=previous.id,
            event_type="asserted",
            recorded_at=txn_time,
            actor_type=successor.actor_type,
            actor_reference=successor.actor_reference,
            event_payload={"corrected_from": str(previous.id)},
        )
    )
    session.add(
        ClaimAssertionEvent(
            id=uuid4(),
            assertion_id=new_assertion.id,
            related_assertion_id=previous.id,
            event_type="corrected",
            recorded_at=txn_time,
            actor_type=successor.actor_type,
            actor_reference=successor.actor_reference,
            event_payload=successor.event_payload or {},
        )
    )
    session.flush()
    return SupersedeResult(previous=previous, successor=new_assertion, transaction_time=txn_time)
