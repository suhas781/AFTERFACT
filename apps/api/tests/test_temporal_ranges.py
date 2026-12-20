"""Closed-open tstzrange constraint tests."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from afterfact.temporal.assertions import AssertionCreate, create_initial_assertion
from afterfact.temporal.ranges import closed_open_range


def _seed_source_version(api_client: TestClient) -> str:
    source_id = api_client.post(
        "/api/v1/sources",
        json={"source_type": "pdf", "display_name": "Range fixture"},
    ).json()["id"]
    return api_client.post(
        f"/api/v1/sources/{source_id}/versions",
        json={
            "version_number": 1,
            "content_sha256": f"{7:064x}",
            "media_type": "application/pdf",
            "byte_size": 10,
            "received_at": "2027-01-04T10:00:00Z",
        },
    ).json()["id"]


def _insert_raw(
    db_session: Session,
    *,
    source_version_id: str,
    valid_sql: str,
    recorded_sql: str,
) -> None:
    db_session.execute(
        text(
            f"""
            INSERT INTO claim_assertions (
                id, assertion_series_id, version_number, source_version_id,
                subject_key, predicate, object_value, valid_during, recorded_during,
                source_locator, assertion_origin
            ) VALUES (
                :id, :series, 1, :source_version_id,
                'supplier:1', 'bank_reference', '{{"value":"A"}}'::jsonb,
                {valid_sql}, {recorded_sql},
                '{{}}'::jsonb, 'human'
            )
            """
        ),
        {
            "id": str(uuid4()),
            "series": str(uuid4()),
            "source_version_id": source_version_id,
        },
    )


def test_accept_valid_closed_open_range(api_client: TestClient, db_session: Session) -> None:
    from uuid import UUID

    source_version_id = _seed_source_version(api_client)
    assertion = create_initial_assertion(
        db_session,
        AssertionCreate(
            assertion_series_id=uuid4(),
            version_number=1,
            source_version_id=UUID(source_version_id),
            subject_key="supplier:1",
            predicate="bank_reference",
            object_value={"value": "BANK-A"},
            valid_from=datetime(2027, 1, 1, tzinfo=UTC),
            valid_to=datetime(2027, 2, 1, tzinfo=UTC),
            source_locator={"page": 1},
            assertion_origin="human",
        ),
    )
    db_session.commit()
    assert assertion.id is not None


def test_reject_empty_ranges(api_client: TestClient, db_session: Session) -> None:
    source_version_id = _seed_source_version(api_client)
    with pytest.raises(DBAPIError):
        _insert_raw(
            db_session,
            source_version_id=source_version_id,
            valid_sql="tstzrange('2027-01-01+00', '2027-01-01+00', '[)')",
            recorded_sql="tstzrange('2027-01-01+00', NULL, '[)')",
        )
        db_session.commit()
    db_session.rollback()


def test_reject_inclusive_upper_boundaries(api_client: TestClient, db_session: Session) -> None:
    source_version_id = _seed_source_version(api_client)
    with pytest.raises(DBAPIError):
        _insert_raw(
            db_session,
            source_version_id=source_version_id,
            valid_sql="tstzrange('2027-01-01+00', '2027-02-01+00', '[]')",
            recorded_sql="tstzrange('2027-01-01+00', NULL, '[)')",
        )
        db_session.commit()
    db_session.rollback()


def test_reject_missing_lower_boundaries(api_client: TestClient, db_session: Session) -> None:
    source_version_id = _seed_source_version(api_client)
    with pytest.raises(DBAPIError):
        _insert_raw(
            db_session,
            source_version_id=source_version_id,
            valid_sql="tstzrange(NULL, '2027-02-01+00', '[)')",
            recorded_sql="tstzrange('2027-01-01+00', NULL, '[)')",
        )
        db_session.commit()
    db_session.rollback()


def test_lower_boundary_matches_upper_does_not(api_client: TestClient, db_session: Session) -> None:
    from uuid import UUID

    source_version_id = _seed_source_version(api_client)
    assertion = create_initial_assertion(
        db_session,
        AssertionCreate(
            assertion_series_id=uuid4(),
            version_number=1,
            source_version_id=UUID(source_version_id),
            subject_key="supplier:1",
            predicate="bank_reference",
            object_value={"value": "BANK-A"},
            valid_from=datetime(2027, 1, 1, tzinfo=UTC),
            valid_to=datetime(2027, 2, 1, tzinfo=UTC),
            source_locator={},
            assertion_origin="human",
        ),
    )
    db_session.commit()

    lower_hit = db_session.scalar(
        text("SELECT id FROM claim_assertions WHERE valid_during @> CAST(:ts AS timestamptz)"),
        {"ts": "2027-01-01T00:00:00+00:00"},
    )
    upper_miss = db_session.scalar(
        text("SELECT id FROM claim_assertions WHERE valid_during @> CAST(:ts AS timestamptz)"),
        {"ts": "2027-02-01T00:00:00+00:00"},
    )
    assert lower_hit == assertion.id
    assert upper_miss is None


def test_unbounded_upper_ranges_work(api_client: TestClient, db_session: Session) -> None:
    from uuid import UUID

    source_version_id = _seed_source_version(api_client)
    assertion = create_initial_assertion(
        db_session,
        AssertionCreate(
            assertion_series_id=uuid4(),
            version_number=1,
            source_version_id=UUID(source_version_id),
            subject_key="supplier:1",
            predicate="bank_reference",
            object_value={"value": "BANK-A"},
            valid_from=datetime(2027, 1, 1, tzinfo=UTC),
            valid_to=None,
            source_locator={},
            assertion_origin="human",
        ),
    )
    db_session.commit()
    far_future = db_session.scalar(
        text(
            "SELECT id FROM claim_assertions "
            "WHERE id = :id AND valid_during @> CAST(:ts AS timestamptz)"
        ),
        {"id": assertion.id, "ts": "2099-01-01T00:00:00+00:00"},
    )
    assert far_future == assertion.id


def test_closed_open_helper_rejects_inverted_bounds() -> None:
    with pytest.raises(ValueError):
        closed_open_range(
            datetime(2027, 2, 1, tzinfo=UTC),
            datetime(2027, 1, 1, tzinfo=UTC),
        )


def test_naive_datetime_rejected() -> None:
    with pytest.raises(ValueError):
        closed_open_range(datetime(2027, 1, 1), None)
