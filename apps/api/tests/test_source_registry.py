"""Source registry API and immutability tests."""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from afterfact.db.models import SourceVersion


def _sha(n: int = 1) -> str:
    return f"{n:064x}"


def test_create_source_document(api_client: TestClient) -> None:
    response = api_client.post(
        "/api/v1/sources",
        json={
            "source_type": "pdf",
            "display_name": "Supplier pack",
            "external_reference": "FIX-1",
            "metadata": {"case": "demo"},
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["source_type"] == "pdf"
    assert body["display_name"] == "Supplier pack"
    assert body["versions"] == []


def test_register_first_and_second_version(api_client: TestClient) -> None:
    source_id = api_client.post(
        "/api/v1/sources",
        json={"source_type": "pdf", "display_name": "Bank letter"},
    ).json()["id"]

    first = api_client.post(
        f"/api/v1/sources/{source_id}/versions",
        json={
            "version_number": 1,
            "content_sha256": _sha(1),
            "media_type": "application/pdf",
            "byte_size": 128,
            "received_at": "2027-01-04T10:00:00Z",
        },
    )
    assert first.status_code == 201
    assert first.json()["version_number"] == 1

    second = api_client.post(
        f"/api/v1/sources/{source_id}/versions",
        json={
            "version_number": 2,
            "content_sha256": _sha(2),
            "media_type": "application/pdf",
            "byte_size": 256,
            "received_at": "2027-01-19T10:00:00Z",
        },
    )
    assert second.status_code == 201

    detail = api_client.get(f"/api/v1/sources/{source_id}")
    assert detail.status_code == 200
    assert [v["version_number"] for v in detail.json()["versions"]] == [1, 2]


def test_reject_duplicate_version_number(api_client: TestClient) -> None:
    source_id = api_client.post(
        "/api/v1/sources",
        json={"source_type": "pdf", "display_name": "Dup"},
    ).json()["id"]
    payload = {
        "version_number": 1,
        "content_sha256": _sha(3),
        "media_type": "application/pdf",
        "byte_size": 10,
        "received_at": "2027-01-04T10:00:00Z",
    }
    assert api_client.post(f"/api/v1/sources/{source_id}/versions", json=payload).status_code == 201
    conflict = api_client.post(f"/api/v1/sources/{source_id}/versions", json=payload)
    assert conflict.status_code == 409


def test_reject_malformed_sha256(api_client: TestClient) -> None:
    source_id = api_client.post(
        "/api/v1/sources",
        json={"source_type": "pdf", "display_name": "Bad hash"},
    ).json()["id"]
    response = api_client.post(
        f"/api/v1/sources/{source_id}/versions",
        json={
            "version_number": 1,
            "content_sha256": "not-a-hash",
            "media_type": "application/pdf",
            "byte_size": 10,
            "received_at": "2027-01-04T10:00:00Z",
        },
    )
    assert response.status_code == 422


def test_reject_negative_file_size(api_client: TestClient) -> None:
    source_id = api_client.post(
        "/api/v1/sources",
        json={"source_type": "pdf", "display_name": "Neg size"},
    ).json()["id"]
    response = api_client.post(
        f"/api/v1/sources/{source_id}/versions",
        json={
            "version_number": 1,
            "content_sha256": _sha(4),
            "media_type": "application/pdf",
            "byte_size": -1,
            "received_at": "2027-01-04T10:00:00Z",
        },
    )
    assert response.status_code == 422


def test_reject_nonexistent_source_reference(api_client: TestClient) -> None:
    response = api_client.post(
        f"/api/v1/sources/{uuid4()}/versions",
        json={
            "version_number": 1,
            "content_sha256": _sha(5),
            "media_type": "application/pdf",
            "byte_size": 10,
            "received_at": "2027-01-04T10:00:00Z",
        },
    )
    assert response.status_code == 404


def test_reject_update_or_delete_of_source_versions(
    api_client: TestClient, db_session: Session
) -> None:
    source_id = api_client.post(
        "/api/v1/sources",
        json={"source_type": "pdf", "display_name": "Immutable"},
    ).json()["id"]
    version_id = api_client.post(
        f"/api/v1/sources/{source_id}/versions",
        json={
            "version_number": 1,
            "content_sha256": _sha(6),
            "media_type": "application/pdf",
            "byte_size": 10,
            "received_at": "2027-01-04T10:00:00Z",
        },
    ).json()["id"]

    with pytest.raises(DBAPIError):
        db_session.execute(
            text("UPDATE source_versions SET media_type = 'text/plain' WHERE id = :id"),
            {"id": version_id},
        )
        db_session.commit()
    db_session.rollback()

    with pytest.raises(DBAPIError):
        db_session.execute(text("DELETE FROM source_versions WHERE id = :id"), {"id": version_id})
        db_session.commit()
    db_session.rollback()

    assert db_session.get(SourceVersion, version_id) is not None
