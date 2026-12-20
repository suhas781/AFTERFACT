"""Timeline aggregation endpoint tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from afterfact.db.models import SourceDocument


def test_timeline_empty(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/timeline")
    assert response.status_code == 200
    body = response.json()
    assert body["events"] == []
    assert body["total"] == 0


def test_timeline_includes_source_and_filters(api_client: TestClient, db_session: Session) -> None:
    now = datetime.now(UTC)
    doc = SourceDocument(
        id=uuid4(),
        source_type="pdf",
        display_name="Timeline Fixture",
        created_at=now,
        updated_at=now,
    )
    db_session.add(doc)
    db_session.commit()

    response = api_client.get("/api/v1/timeline")
    assert response.status_code == 200
    events = response.json()["events"]
    assert any(e["event_type"] == "source_registration" for e in events)

    # recorded window in the past should exclude
    past = (now - timedelta(days=2)).isoformat()
    older = (now - timedelta(days=1)).isoformat()
    filtered = api_client.get(
        "/api/v1/timeline", params={"recorded_from": past, "recorded_to": older}
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 0
