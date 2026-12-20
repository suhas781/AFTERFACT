"""Bitemporal as-of queries, conflict coexistence, and atomic supersession."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta  # timedelta used for later_known
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from afterfact.db.models import ClaimAssertion, ClaimAssertionEvent
from afterfact.temporal.assertions import (
    AssertionCreate,
    create_initial_assertion,
    supersede_assertion,
)
from afterfact.temporal.queries import get_assertions_as_of


def _sha(n: int) -> str:
    return f"{n:064x}"


def _source_version(api_client: TestClient, n: int = 1) -> UUID:
    source_id = api_client.post(
        "/api/v1/sources",
        json={"source_type": "pdf", "display_name": f"Source {n}"},
    ).json()["id"]
    version_id = api_client.post(
        f"/api/v1/sources/{source_id}/versions",
        json={
            "version_number": 1,
            "content_sha256": _sha(20 + n),
            "media_type": "application/pdf",
            "byte_size": 32,
            "received_at": "2027-01-04T10:00:00Z",
        },
    ).json()["id"]
    return UUID(version_id)


def test_historical_as_of_and_late_correction(api_client: TestClient, db_session: Session) -> None:
    source_v1 = _source_version(api_client, 1)
    source_v2 = _source_version(api_client, 2)
    series = uuid4()

    first = create_initial_assertion(
        db_session,
        AssertionCreate(
            assertion_series_id=series,
            version_number=1,
            source_version_id=source_v1,
            subject_key="supplier:acme",
            predicate="bank_reference",
            object_value={"value": "BANK-A"},
            valid_from=datetime(2027, 1, 1, tzinfo=UTC),
            valid_to=None,
            source_locator={"page": 1},
            assertion_origin="human",
        ),
    )
    db_session.commit()

    # Use the inclusive recorded lower bound so later supersession (seconds later)
    # cannot push this instant into the successor's recorded interval.
    known_before = first.recorded_during.lower
    valid_mid = datetime(2027, 1, 15, tzinfo=UTC)
    early = get_assertions_as_of(db_session, valid_at=valid_mid, known_at=known_before)
    assert len(early) == 1
    assert early[0].object_value["value"] == "BANK-A"

    # Simulate later knowledge by superseding (closes recorded interval at txn time).
    result = supersede_assertion(
        db_session,
        previous_assertion_id=first.id,
        successor=AssertionCreate(
            assertion_series_id=series,
            version_number=2,
            source_version_id=source_v2,
            subject_key="supplier:acme",
            predicate="bank_reference",
            object_value={"value": "BANK-B"},
            valid_from=datetime(2027, 1, 14, tzinfo=UTC),
            valid_to=None,
            source_locator={"page": 1},
            assertion_origin="human",
        ),
    )
    db_session.commit()

    # Late-arriving correction must not appear in earlier knowledge-time query.
    still_early = get_assertions_as_of(db_session, valid_at=valid_mid, known_at=known_before)
    assert len(still_early) == 1
    assert still_early[0].id == first.id
    assert still_early[0].object_value["value"] == "BANK-A"

    later_known = result.transaction_time + timedelta(seconds=1)
    after = get_assertions_as_of(db_session, valid_at=valid_mid, known_at=later_known)
    assert len(after) == 1
    assert after[0].id == result.successor.id
    assert after[0].object_value["value"] == "BANK-B"

    # Old version remains available for historical reconstruction.
    historical = get_assertions_as_of(db_session, valid_at=valid_mid, known_at=known_before)
    assert historical[0].id == first.id
    reloaded = db_session.get(ClaimAssertion, first.id)
    assert reloaded is not None
    assert reloaded.recorded_during.upper == result.transaction_time


def test_conflicting_series_coexist(api_client: TestClient, db_session: Session) -> None:
    source_a = _source_version(api_client, 3)
    source_b = _source_version(api_client, 4)
    create_initial_assertion(
        db_session,
        AssertionCreate(
            assertion_series_id=uuid4(),
            version_number=1,
            source_version_id=source_a,
            subject_key="supplier:acme",
            predicate="bank_reference",
            object_value={"value": "BANK-A"},
            valid_from=datetime(2027, 1, 1, tzinfo=UTC),
            valid_to=None,
            source_locator={},
            assertion_origin="human",
        ),
    )
    create_initial_assertion(
        db_session,
        AssertionCreate(
            assertion_series_id=uuid4(),
            version_number=1,
            source_version_id=source_b,
            subject_key="supplier:acme",
            predicate="bank_reference",
            object_value={"value": "BANK-B"},
            valid_from=datetime(2027, 1, 1, tzinfo=UTC),
            valid_to=None,
            source_locator={},
            assertion_origin="human",
        ),
    )
    db_session.commit()
    rows = get_assertions_as_of(
        db_session,
        valid_at=datetime(2027, 1, 15, tzinfo=UTC),
        known_at=datetime(2027, 12, 31, tzinfo=UTC),
        subject_key="supplier:acme",
    )
    values = sorted(row.object_value["value"] for row in rows)
    assert values == ["BANK-A", "BANK-B"]


def test_same_series_recorded_intervals_cannot_overlap(
    api_client: TestClient, db_session: Session
) -> None:
    source_version_id = _source_version(api_client, 5)
    series = uuid4()
    create_initial_assertion(
        db_session,
        AssertionCreate(
            assertion_series_id=series,
            version_number=1,
            source_version_id=source_version_id,
            subject_key="supplier:acme",
            predicate="bank_reference",
            object_value={"value": "BANK-A"},
            valid_from=datetime(2027, 1, 1, tzinfo=UTC),
            valid_to=None,
            source_locator={},
            assertion_origin="human",
        ),
    )
    db_session.commit()

    with pytest.raises((IntegrityError, DBAPIError)):
        db_session.execute(
            text(
                """
                INSERT INTO claim_assertions (
                    id, assertion_series_id, version_number, source_version_id,
                    subject_key, predicate, object_value, valid_during, recorded_during,
                    source_locator, assertion_origin
                ) VALUES (
                    :id, :series, 2, :source_version_id,
                    'supplier:acme', 'bank_reference', '{"value":"X"}'::jsonb,
                    tstzrange('2027-01-01+00', NULL, '[)'),
                    tstzrange('2020-01-01+00', NULL, '[)'),
                    '{}'::jsonb, 'human'
                )
                """
            ),
            {
                "id": str(uuid4()),
                "series": str(series),
                "source_version_id": str(source_version_id),
            },
        )
        db_session.commit()
    db_session.rollback()


def test_mutate_assertion_content_fails(api_client: TestClient, db_session: Session) -> None:
    source_version_id = _source_version(api_client, 6)
    assertion = create_initial_assertion(
        db_session,
        AssertionCreate(
            assertion_series_id=uuid4(),
            version_number=1,
            source_version_id=source_version_id,
            subject_key="supplier:acme",
            predicate="bank_reference",
            object_value={"value": "BANK-A"},
            valid_from=datetime(2027, 1, 1, tzinfo=UTC),
            valid_to=None,
            source_locator={},
            assertion_origin="human",
        ),
    )
    db_session.commit()

    with pytest.raises(DBAPIError):
        db_session.execute(
            text(
                'UPDATE claim_assertions SET object_value = \'{"value":"MUTATED"}\'::jsonb '
                "WHERE id = :id"
            ),
            {"id": assertion.id},
        )
        db_session.commit()
    db_session.rollback()


def test_delete_assertion_event_fails(api_client: TestClient, db_session: Session) -> None:
    source_version_id = _source_version(api_client, 7)
    assertion = create_initial_assertion(
        db_session,
        AssertionCreate(
            assertion_series_id=uuid4(),
            version_number=1,
            source_version_id=source_version_id,
            subject_key="supplier:acme",
            predicate="bank_reference",
            object_value={"value": "BANK-A"},
            valid_from=datetime(2027, 1, 1, tzinfo=UTC),
            valid_to=None,
            source_locator={},
            assertion_origin="human",
        ),
    )
    db_session.commit()
    from sqlalchemy import select

    event = db_session.scalars(
        select(ClaimAssertionEvent).where(ClaimAssertionEvent.assertion_id == assertion.id)
    ).one()

    with pytest.raises(DBAPIError):
        db_session.execute(
            text("DELETE FROM claim_assertion_events WHERE id = :id"),
            {"id": event.id},
        )
        db_session.commit()
    db_session.rollback()


def test_failed_version_creation_does_not_leave_partial_close(
    api_client: TestClient, db_session: Session
) -> None:
    source_version_id = _source_version(api_client, 8)
    series = uuid4()
    first = create_initial_assertion(
        db_session,
        AssertionCreate(
            assertion_series_id=series,
            version_number=1,
            source_version_id=source_version_id,
            subject_key="supplier:acme",
            predicate="bank_reference",
            object_value={"value": "BANK-A"},
            valid_from=datetime(2027, 1, 1, tzinfo=UTC),
            valid_to=None,
            source_locator={},
            assertion_origin="human",
        ),
    )
    db_session.commit()
    original_lower = first.recorded_during.lower

    # Fail after the previous interval is closed (FK violation on successor source).
    with pytest.raises((IntegrityError, DBAPIError)):
        supersede_assertion(
            db_session,
            previous_assertion_id=first.id,
            successor=AssertionCreate(
                assertion_series_id=series,
                version_number=2,
                source_version_id=uuid4(),  # nonexistent FK
                subject_key="supplier:acme",
                predicate="bank_reference",
                object_value={"value": "BANK-B"},
                valid_from=datetime(2027, 1, 14, tzinfo=UTC),
                valid_to=None,
                source_locator={},
                assertion_origin="human",
            ),
        )
        db_session.commit()
    db_session.rollback()

    db_session.expire_all()
    reloaded = db_session.get(ClaimAssertion, first.id)
    assert reloaded is not None
    assert reloaded.recorded_during.upper is None
    assert reloaded.recorded_during.lower == original_lower


def test_delete_assertion_fails(api_client: TestClient, db_session: Session) -> None:
    source_version_id = _source_version(api_client, 9)
    assertion = create_initial_assertion(
        db_session,
        AssertionCreate(
            assertion_series_id=uuid4(),
            version_number=1,
            source_version_id=source_version_id,
            subject_key="supplier:acme",
            predicate="bank_reference",
            object_value={"value": "BANK-A"},
            valid_from=datetime(2027, 1, 1, tzinfo=UTC),
            valid_to=None,
            source_locator={},
            assertion_origin="human",
        ),
    )
    db_session.commit()
    with pytest.raises(DBAPIError):
        db_session.execute(
            text("DELETE FROM claim_assertions WHERE id = :id"),
            {"id": assertion.id},
        )
        db_session.commit()
    db_session.rollback()
