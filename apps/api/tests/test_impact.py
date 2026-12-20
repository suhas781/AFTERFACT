"""Dependency edges, impact analysis, false-invalidation, and case lifecycle tests."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from afterfact.db.models import ClaimAssertion, DecisionRecord, ImpactCase
from afterfact.impact.dependencies import (
    decisions_depending_on_claim,
    list_edges_for_claim,
    path_for_claim_decision,
)
from afterfact.temporal.assertions import (
    AssertionCreate,
    create_initial_assertion,
    supersede_assertion,
)


def _sha(n: int) -> str:
    return f"{n:064x}"


def _policy_content() -> dict[str, Any]:
    return {
        "rule_id": "require_independent_bank_change_verification",
        "rule_version": "1",
        "bank_predicate": "bank_reference",
        "independent_verification_predicate": "bank_reference_independent_verification",
    }


def _source_version(api_client: TestClient, n: int) -> UUID:
    source_id = api_client.post(
        "/api/v1/sources",
        json={"source_type": "pdf", "display_name": f"Impact Doc {n}"},
    ).json()["id"]
    return UUID(
        api_client.post(
            f"/api/v1/sources/{source_id}/versions",
            json={
                "version_number": 1,
                "content_sha256": _sha(200 + n),
                "media_type": "application/pdf",
                "byte_size": 32,
                "received_at": "2027-01-04T10:00:00Z",
            },
        ).json()["id"]
    )


def _assertion(
    db_session: Session,
    *,
    source_version_id: UUID,
    subject: str,
    predicate: str,
    value: str,
    valid_from: datetime | None = None,
    valid_to: datetime | None = None,
    series: UUID | None = None,
) -> UUID:
    assertion = create_initial_assertion(
        db_session,
        AssertionCreate(
            assertion_series_id=series or uuid4(),
            version_number=1,
            source_version_id=source_version_id,
            subject_key=subject,
            predicate=predicate,
            object_value={"value": value},
            valid_from=valid_from or datetime(2027, 1, 1, tzinfo=UTC),
            valid_to=valid_to,
            source_locator={"page": 1},
            assertion_origin="human",
        ),
    )
    db_session.commit()
    return assertion.id


def _correct_assertion(
    db_session: Session,
    *,
    previous_id: UUID,
    source_version_id: UUID,
    value: str,
) -> UUID:
    previous = db_session.get(ClaimAssertion, previous_id)
    assert previous is not None
    result = supersede_assertion(
        db_session,
        previous_assertion_id=previous_id,
        successor=AssertionCreate(
            assertion_series_id=previous.assertion_series_id,
            version_number=previous.version_number + 1,
            source_version_id=source_version_id,
            subject_key=previous.subject_key,
            predicate=previous.predicate,
            object_value={"value": value},
            valid_from=previous.valid_during.lower,
            valid_to=previous.valid_during.upper,
            source_locator={"page": 1},
            assertion_origin="human",
        ),
    )
    db_session.commit()
    return result.successor.id


def _seed_policy(api_client: TestClient) -> tuple[UUID, UUID]:
    policy_id = UUID(
        api_client.post(
            "/api/v1/policies",
            json={"policy_key": f"impact-pol-{uuid4()}", "title": "Impact policy"},
        ).json()["id"]
    )
    version_id = UUID(
        api_client.post(
            f"/api/v1/policies/{policy_id}/versions",
            json={
                "version_number": 1,
                "policy_content": _policy_content(),
                "effective_from": "2027-01-01T00:00:00Z",
            },
        ).json()["id"]
    )
    return policy_id, version_id


def _make_decision(
    api_client: TestClient,
    *,
    policy_version_id: UUID,
    previous: UUID,
    proposed: UUID,
    subject: str = "supplier:acme",
    # known_at must be in the past relative to wall-clock so late corrections qualify.
    known_at: str = "2020-01-20T00:00:00Z",
    valid_at: str = "2027-01-15T00:00:00Z",
) -> dict[str, Any]:
    response = api_client.post(
        "/api/v1/decisions",
        json={
            "decision_key": f"D-{uuid4()}",
            "subject_key": subject,
            "valid_at": valid_at,
            "known_at": known_at,
            "policy_version_id": str(policy_version_id),
            "previous_assertion_id": str(previous),
            "proposed_assertion_id": str(proposed),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_dependency_edges_source_claim_decision(
    api_client: TestClient, db_session: Session
) -> None:
    _, policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 1),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 2),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-B",
    )
    decision = _make_decision(
        api_client,
        policy_version_id=policy_version_id,
        previous=previous,
        proposed=proposed,
    )
    edges = list_edges_for_claim(db_session, previous)
    types = {edge.edge_type for edge in edges}
    assert "source_to_claim" in types
    assert "claim_to_decision" in types
    assert decisions_depending_on_claim(db_session, previous) == [UUID(decision["id"])]
    path = path_for_claim_decision(db_session, previous, UUID(decision["id"]))
    assert any(item["edge_type"] == "claim_to_decision" for item in path)
    assert any(item["edge_type"] == "source_to_claim" for item in path)


def test_corrected_assertion_creates_reassessment(
    api_client: TestClient, db_session: Session
) -> None:
    _, policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 3),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 4),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-B",
    )
    decision = _make_decision(
        api_client,
        policy_version_id=policy_version_id,
        previous=previous,
        proposed=proposed,
    )
    correction = _correct_assertion(
        db_session,
        previous_id=previous,
        source_version_id=_source_version(api_client, 5),
        value="BANK-A-FIXED",
    )

    analysis = api_client.post(
        "/api/v1/impact-analysis",
        json={
            "trigger_type": "assertion_correction",
            "trigger_assertion_id": str(correction),
            "related_assertion_id": str(previous),
        },
    )
    assert analysis.status_code == 201, analysis.text
    body = analysis.json()
    assert body["elapsed_ms"] >= 0
    assert body["classification_counts"].get("reassessment_required", 0) == 1
    assert len(body["created_impact_case_ids"]) == 1
    case = api_client.get(f"/api/v1/impact-cases/{body['created_impact_case_ids'][0]}")
    assert case.json()["decision_record_id"] == decision["id"]
    assert case.json()["status"] == "opened"
    assert "superseding_or_correcting_assertion_used_by_decision" in case.json()["reason_codes"]


def test_unrelated_assertion_no_case(api_client: TestClient, db_session: Session) -> None:
    _, policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 6),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 7),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-B",
    )
    _make_decision(
        api_client,
        policy_version_id=policy_version_id,
        previous=previous,
        proposed=proposed,
    )
    unrelated = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 8),
        subject="supplier:other",
        predicate="address",
        value="Somewhere",
    )
    analysis = api_client.post(
        "/api/v1/impact-analysis",
        json={
            "trigger_type": "assertion_correction",
            "trigger_assertion_id": str(unrelated),
            "related_assertion_id": str(unrelated),
        },
    )
    assert analysis.status_code == 201
    assert analysis.json()["created_impact_case_ids"] == []
    assert "no_decisions_depend_on_assertion" in analysis.json()["notes"]


def test_valid_time_non_overlap_unaffected(
    api_client: TestClient, db_session: Session
) -> None:
    _, policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 9),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
        valid_from=datetime(2027, 1, 1, tzinfo=UTC),
        valid_to=datetime(2027, 1, 10, tzinfo=UTC),
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 10),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-B",
    )
    _make_decision(
        api_client,
        policy_version_id=policy_version_id,
        previous=previous,
        proposed=proposed,
    )
    correction = _correct_assertion(
        db_session,
        previous_id=previous,
        source_version_id=_source_version(api_client, 11),
        value="BANK-A2",
    )
    analysis = api_client.post(
        "/api/v1/impact-analysis",
        json={
            "trigger_type": "assertion_correction",
            "trigger_assertion_id": str(correction),
            "related_assertion_id": str(previous),
        },
    )
    body = analysis.json()
    assert body["classification_counts"].get("unaffected", 0) == 1
    assert body["created_impact_case_ids"] == []


def test_future_only_policy_unaffected(api_client: TestClient, db_session: Session) -> None:
    policy_id, policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 12),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 13),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    _make_decision(
        api_client,
        policy_version_id=policy_version_id,
        previous=previous,
        proposed=proposed,
    )
    future = api_client.post(
        f"/api/v1/policies/{policy_id}/versions",
        json={
            "version_number": 2,
            "policy_content": {**_policy_content(), "notes": "future"},
            "effective_from": "2028-01-01T00:00:00Z",
        },
    )
    assert future.status_code == 201
    analysis = api_client.post(
        "/api/v1/impact-analysis",
        json={
            "trigger_type": "policy_version_change",
            "trigger_policy_version_id": future.json()["id"],
        },
    )
    body = analysis.json()
    assert body["classification_counts"].get("unaffected", 0) == 1
    assert body["created_impact_case_ids"] == []


def test_retrospective_policy_requires_reassessment(
    api_client: TestClient, db_session: Session
) -> None:
    policy_id, policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 14),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 15),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    _make_decision(
        api_client,
        policy_version_id=policy_version_id,
        previous=previous,
        proposed=proposed,
    )
    newer = api_client.post(
        f"/api/v1/policies/{policy_id}/versions",
        json={
            "version_number": 2,
            "policy_content": {**_policy_content(), "notes": "retrospective"},
            "effective_from": "2027-01-01T00:00:00Z",
        },
    )
    analysis = api_client.post(
        "/api/v1/impact-analysis",
        json={
            "trigger_type": "policy_version_change",
            "trigger_policy_version_id": newer.json()["id"],
        },
    )
    body = analysis.json()
    assert body["classification_counts"].get("reassessment_required", 0) == 1
    assert len(body["created_impact_case_ids"]) == 1


def test_conflicting_source_suggests_review_not_auto_invalidate(
    api_client: TestClient, db_session: Session
) -> None:
    _, policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 16),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 17),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-B",
    )
    _make_decision(
        api_client,
        policy_version_id=policy_version_id,
        previous=previous,
        proposed=proposed,
    )
    conflict = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 18),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-Z",
        series=uuid4(),
    )
    analysis = api_client.post(
        "/api/v1/impact-analysis",
        json={
            "trigger_type": "conflicting_assertion",
            "trigger_assertion_id": str(conflict),
        },
    )
    body = analysis.json()
    assert body["classification_counts"].get("review_suggested", 0) >= 1
    assert body["classification_counts"].get("reassessment_required", 0) == 0


def test_correction_to_unused_claim_no_case(
    api_client: TestClient, db_session: Session
) -> None:
    _, policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 19),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 20),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-B",
    )
    unused = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 21),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-UNUSED",
    )
    _make_decision(
        api_client,
        policy_version_id=policy_version_id,
        previous=previous,
        proposed=proposed,
    )
    correction = _correct_assertion(
        db_session,
        previous_id=unused,
        source_version_id=_source_version(api_client, 22),
        value="BANK-UNUSED-FIXED",
    )
    analysis = api_client.post(
        "/api/v1/impact-analysis",
        json={
            "trigger_type": "assertion_correction",
            "trigger_assertion_id": str(correction),
            "related_assertion_id": str(unused),
        },
    )
    assert analysis.json()["created_impact_case_ids"] == []
    assert "no_decisions_depend_on_assertion" in analysis.json()["notes"]


def test_dedupe_and_case_lifecycle(api_client: TestClient, db_session: Session) -> None:
    _, policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 23),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 24),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-B",
    )
    _make_decision(
        api_client,
        policy_version_id=policy_version_id,
        previous=previous,
        proposed=proposed,
    )
    correction = _correct_assertion(
        db_session,
        previous_id=previous,
        source_version_id=_source_version(api_client, 25),
        value="BANK-A2",
    )
    payload = {
        "trigger_type": "assertion_correction",
        "trigger_assertion_id": str(correction),
        "related_assertion_id": str(previous),
    }
    first = api_client.post("/api/v1/impact-analysis", json=payload).json()
    second = api_client.post("/api/v1/impact-analysis", json=payload).json()
    assert len(first["created_impact_case_ids"]) == 1
    assert second["created_impact_case_ids"] == []
    assert len(second["skipped_duplicate_fingerprints"]) == 1

    case_id = first["created_impact_case_ids"][0]
    started = api_client.post(
        f"/api/v1/impact-cases/{case_id}/events",
        json={"event_type": "review_started", "actor_type": "human"},
    )
    assert started.status_code == 201
    assert started.json()["status"] == "review_started"

    repeated = api_client.post(
        f"/api/v1/impact-cases/{case_id}/events",
        json={"event_type": "review_started", "actor_type": "human"},
    )
    assert repeated.status_code == 409

    resolved = api_client.post(
        f"/api/v1/impact-cases/{case_id}/events",
        json={"event_type": "resolved", "actor_type": "human"},
    )
    assert resolved.status_code == 201
    assert resolved.json()["status"] == "resolved"

    after_terminal = api_client.post(
        f"/api/v1/impact-cases/{case_id}/events",
        json={"event_type": "dismissed", "actor_type": "human"},
    )
    assert after_terminal.status_code == 409


def test_impact_does_not_mutate_decisions(
    api_client: TestClient, db_session: Session
) -> None:
    _, policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 26),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 27),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-B",
    )
    decision = _make_decision(
        api_client,
        policy_version_id=policy_version_id,
        previous=previous,
        proposed=proposed,
    )
    before_hash = decision["snapshot_sha256"]
    before_outcome = decision["outcome"]
    correction = _correct_assertion(
        db_session,
        previous_id=previous,
        source_version_id=_source_version(api_client, 28),
        value="BANK-A2",
    )
    api_client.post(
        "/api/v1/impact-analysis",
        json={
            "trigger_type": "assertion_correction",
            "trigger_assertion_id": str(correction),
            "related_assertion_id": str(previous),
        },
    )
    detail = api_client.get(f"/api/v1/decisions/{decision['id']}")
    assert detail.json()["snapshot_sha256"] == before_hash
    assert detail.json()["outcome"] == before_outcome
    assert db_session.get(DecisionRecord, UUID(decision["id"])) is not None


def test_impact_case_events_append_only(
    api_client: TestClient, db_session: Session
) -> None:
    _, policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 29),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 30),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-B",
    )
    _make_decision(
        api_client,
        policy_version_id=policy_version_id,
        previous=previous,
        proposed=proposed,
    )
    correction = _correct_assertion(
        db_session,
        previous_id=previous,
        source_version_id=_source_version(api_client, 31),
        value="BANK-A2",
    )
    case_id = UUID(
        api_client.post(
            "/api/v1/impact-analysis",
            json={
                "trigger_type": "assertion_correction",
                "trigger_assertion_id": str(correction),
                "related_assertion_id": str(previous),
            },
        ).json()["created_impact_case_ids"][0]
    )

    with pytest.raises(DBAPIError):
        db_session.execute(
            text("UPDATE impact_cases SET classification = 'informational' WHERE id = :id"),
            {"id": case_id},
        )
        db_session.commit()
    db_session.rollback()

    event_id = db_session.scalar(
        text("SELECT id FROM impact_case_events WHERE impact_case_id = :id LIMIT 1"),
        {"id": case_id},
    )
    with pytest.raises(DBAPIError):
        db_session.execute(
            text("DELETE FROM impact_case_events WHERE id = :id"),
            {"id": event_id},
        )
        db_session.commit()
    db_session.rollback()
    assert db_session.get(ImpactCase, case_id) is not None


def test_same_policy_version_no_case(api_client: TestClient, db_session: Session) -> None:
    _, policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 32),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 33),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    _make_decision(
        api_client,
        policy_version_id=policy_version_id,
        previous=previous,
        proposed=proposed,
    )
    analysis = api_client.post(
        "/api/v1/impact-analysis",
        json={
            "trigger_type": "policy_version_change",
            "trigger_policy_version_id": str(policy_version_id),
        },
    )
    body = analysis.json()
    assert body["created_impact_case_ids"] == []
    assert body["classification_counts"].get("unaffected", 0) == 1


def test_retracted_assertion_requires_reassessment(
    api_client: TestClient, db_session: Session
) -> None:
    _, policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 34),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 35),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-B",
    )
    _make_decision(
        api_client,
        policy_version_id=policy_version_id,
        previous=previous,
        proposed=proposed,
    )
    analysis = api_client.post(
        "/api/v1/impact-analysis",
        json={
            "trigger_type": "assertion_retraction",
            "trigger_assertion_id": str(previous),
            "related_assertion_id": str(previous),
        },
    )
    body = analysis.json()
    # Retraction of the depended assertion itself: recorded_during.lower is still the
    # original assertion time, which may be after known_at (2020) → reassessment.
    assert body["classification_counts"].get("reassessment_required", 0) == 1


def test_corrupted_snapshot_blocks_analysis(
    api_client: TestClient, db_session: Session
) -> None:
    _, policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 36),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 37),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-B",
    )
    decision = _make_decision(
        api_client,
        policy_version_id=policy_version_id,
        previous=previous,
        proposed=proposed,
    )
    db_session.execute(
        text("ALTER TABLE decision_snapshots DISABLE TRIGGER trg_decision_snapshots_immutable")
    )
    db_session.execute(
        text(
            "UPDATE decision_snapshots SET snapshot_sha256 = :bad WHERE decision_record_id = :id"
        ),
        {"bad": "0" * 64, "id": decision["id"]},
    )
    db_session.execute(
        text("ALTER TABLE decision_snapshots ENABLE TRIGGER trg_decision_snapshots_immutable")
    )
    db_session.commit()

    correction = _correct_assertion(
        db_session,
        previous_id=previous,
        source_version_id=_source_version(api_client, 38),
        value="BANK-A2",
    )
    response = api_client.post(
        "/api/v1/impact-analysis",
        json={
            "trigger_type": "assertion_correction",
            "trigger_assertion_id": str(correction),
            "related_assertion_id": str(previous),
        },
    )
    assert response.status_code == 409


def test_missing_dependency_reported(
    api_client: TestClient, db_session: Session
) -> None:
    """Analysis against an assertion with no decision links reports the gap."""
    unused = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 39),
        subject="supplier:ghost",
        predicate="bank_reference",
        value="NONE",
    )
    analysis = api_client.post(
        "/api/v1/impact-analysis",
        json={
            "trigger_type": "assertion_supersession",
            "trigger_assertion_id": str(unused),
            "related_assertion_id": str(unused),
        },
    )
    assert analysis.status_code == 201
    body = analysis.json()
    assert body["created_impact_case_ids"] == []
    assert "no_decisions_depend_on_assertion" in body["notes"]
