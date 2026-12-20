"""Decision creation, reconstruction, replay, and integrity tests."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from afterfact.db.models import DecisionRecord
from afterfact.decisions.service import replay_decision
from afterfact.policies.rules import DECISION_ENGINE_VERSION
from afterfact.temporal.assertions import AssertionCreate, create_initial_assertion


def _sha(n: int) -> str:
    return f"{n:064x}"


def _policy_content() -> dict[str, Any]:
    return {
        "rule_id": "require_independent_bank_change_verification",
        "rule_version": "1",
        "bank_predicate": "bank_reference",
        "independent_verification_predicate": "bank_reference_independent_verification",
    }


def _seed_policy(api_client: TestClient) -> UUID:
    policy_id = api_client.post(
        "/api/v1/policies",
        json={"policy_key": f"pol-{uuid4()}", "title": "Bank policy"},
    ).json()["id"]
    version_id = api_client.post(
        f"/api/v1/policies/{policy_id}/versions",
        json={
            "version_number": 1,
            "policy_content": _policy_content(),
            "effective_from": "2027-01-01T00:00:00Z",
        },
    ).json()["id"]
    return UUID(version_id)


def _source_version(api_client: TestClient, n: int) -> UUID:
    source_id = api_client.post(
        "/api/v1/sources",
        json={"source_type": "pdf", "display_name": f"Doc {n}"},
    ).json()["id"]
    return UUID(
        api_client.post(
            f"/api/v1/sources/{source_id}/versions",
            json={
                "version_number": 1,
                "content_sha256": _sha(100 + n),
                "media_type": "application/pdf",
                "byte_size": 64,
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
) -> UUID:
    assertion = create_initial_assertion(
        db_session,
        AssertionCreate(
            assertion_series_id=uuid4(),
            version_number=1,
            source_version_id=source_version_id,
            subject_key=subject,
            predicate=predicate,
            object_value={"value": value},
            valid_from=datetime(2027, 1, 1, tzinfo=UTC),
            valid_to=None,
            source_locator={"page": 1},
            assertion_origin="human",
        ),
    )
    db_session.commit()
    return assertion.id


def test_create_decision_with_valid_evidence(api_client: TestClient, db_session: Session) -> None:
    policy_version_id = _seed_policy(api_client)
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
    verification = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 3),
        subject="supplier:acme",
        predicate="bank_reference_independent_verification",
        value="BANK-B",
    )

    response = api_client.post(
        "/api/v1/decisions",
        json={
            "decision_key": f"D-{uuid4()}",
            "subject_key": "supplier:acme",
            "decision_type": "supplier_bank_reference_change",
            "valid_at": "2027-01-15T00:00:00Z",
            "known_at": "2027-01-20T00:00:00Z",
            "policy_version_id": str(policy_version_id),
            "previous_assertion_id": str(previous),
            "proposed_assertion_id": str(proposed),
            "independent_verification_assertion_id": str(verification),
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["outcome"] == "PASS"
    assert body["decision_engine_version"] == DECISION_ENGINE_VERSION
    assert len(body["evidence"]) == 3
    assert body["snapshot_sha256"]
    assert body["rule_results"]["outcome"] == "PASS"

    listed = api_client.get("/api/v1/decisions")
    assert listed.status_code == 200
    assert any(item["id"] == body["id"] for item in listed.json())


def test_reject_invalid_policy_reference(api_client: TestClient) -> None:
    response = api_client.post(
        "/api/v1/decisions",
        json={
            "decision_key": f"D-{uuid4()}",
            "subject_key": "supplier:acme",
            "valid_at": "2027-01-15T00:00:00Z",
            "known_at": "2027-01-20T00:00:00Z",
            "policy_version_id": str(uuid4()),
            "previous_assertion_id": str(uuid4()),
            "proposed_assertion_id": str(uuid4()),
        },
    )
    assert response.status_code == 400


def test_snapshot_preserves_evidence_values(api_client: TestClient, db_session: Session) -> None:
    policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 4),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 5),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-B",
    )
    decision_id = api_client.post(
        "/api/v1/decisions",
        json={
            "decision_key": f"D-{uuid4()}",
            "subject_key": "supplier:acme",
            "valid_at": "2027-01-15T00:00:00Z",
            "known_at": "2027-01-20T00:00:00Z",
            "policy_version_id": str(policy_version_id),
            "previous_assertion_id": str(previous),
            "proposed_assertion_id": str(proposed),
        },
    ).json()["id"]

    reconstruction = api_client.get(f"/api/v1/decisions/{decision_id}/reconstruction")
    assert reconstruction.status_code == 200
    evidence = reconstruction.json()["snapshot_content"]["evidence"]
    values = {item["evidence_role"]: item["object_value"]["value"] for item in evidence}
    assert values["previous_bank_reference"] == "BANK-A"
    assert values["proposed_bank_reference"] == "BANK-B"
    assert reconstruction.json()["historical_decision"]["outcome"] == "REVIEW_REQUIRED"


def test_decision_rollback_on_failure(api_client: TestClient, db_session: Session) -> None:
    policy_version_id = _seed_policy(api_client)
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
    decision_key = f"D-{uuid4()}"
    # First create succeeds.
    assert (
        api_client.post(
            "/api/v1/decisions",
            json={
                "decision_key": decision_key,
                "subject_key": "supplier:acme",
                "valid_at": "2027-01-15T00:00:00Z",
                "known_at": "2027-01-20T00:00:00Z",
                "policy_version_id": str(policy_version_id),
                "previous_assertion_id": str(previous),
                "proposed_assertion_id": str(proposed),
            },
        ).status_code
        == 201
    )
    before = db_session.scalar(text("SELECT count(*) FROM decision_records"))
    # Duplicate decision_key fails; count unchanged.
    failed = api_client.post(
        "/api/v1/decisions",
        json={
            "decision_key": decision_key,
            "subject_key": "supplier:acme",
            "valid_at": "2027-01-15T00:00:00Z",
            "known_at": "2027-01-20T00:00:00Z",
            "policy_version_id": str(policy_version_id),
            "previous_assertion_id": str(previous),
            "proposed_assertion_id": str(proposed),
        },
    )
    assert failed.status_code == 400
    after = db_session.scalar(text("SELECT count(*) FROM decision_records"))
    assert after == before


def test_reconstruction_and_integrity(api_client: TestClient, db_session: Session) -> None:
    policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 8),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 9),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    decision_id = api_client.post(
        "/api/v1/decisions",
        json={
            "decision_key": f"D-{uuid4()}",
            "subject_key": "supplier:acme",
            "valid_at": "2027-01-15T00:00:00Z",
            "known_at": "2027-01-20T00:00:00Z",
            "policy_version_id": str(policy_version_id),
            "previous_assertion_id": str(previous),
            "proposed_assertion_id": str(proposed),
        },
    ).json()["id"]

    ok = api_client.get(f"/api/v1/decisions/{decision_id}/reconstruction")
    assert ok.status_code == 200
    assert ok.json()["integrity_ok"] is True

    # Corrupt snapshot content with user trigger disabled (test DB only).
    db_session.execute(
        text("ALTER TABLE decision_snapshots DISABLE TRIGGER trg_decision_snapshots_immutable")
    )
    db_session.execute(
        text(
            "UPDATE decision_snapshots "
            "SET snapshot_content = jsonb_set(snapshot_content, '{outcome}', '\"TAMPERED\"') "
            "WHERE decision_record_id = :id"
        ),
        {"id": decision_id},
    )
    db_session.execute(
        text("ALTER TABLE decision_snapshots ENABLE TRIGGER trg_decision_snapshots_immutable")
    )
    db_session.commit()
    db_session.expire_all()

    corrupted = api_client.get(f"/api/v1/decisions/{decision_id}/reconstruction")
    assert corrupted.status_code == 409


def test_later_claims_and_policies_do_not_alter_snapshot(
    api_client: TestClient, db_session: Session
) -> None:
    policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 10),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 11),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-B",
    )
    body = api_client.post(
        "/api/v1/decisions",
        json={
            "decision_key": f"D-{uuid4()}",
            "subject_key": "supplier:acme",
            "valid_at": "2027-01-15T00:00:00Z",
            "known_at": "2027-01-20T00:00:00Z",
            "policy_version_id": str(policy_version_id),
            "previous_assertion_id": str(previous),
            "proposed_assertion_id": str(proposed),
        },
    ).json()
    original_hash = body["snapshot_sha256"]
    original_outcome = body["outcome"]

    # Later claim + later policy version must not rewrite the stored decision.
    _assertion(
        db_session,
        source_version_id=_source_version(api_client, 12),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-Z",
    )
    policy_doc_id = db_session.scalar(
        text("SELECT policy_document_id FROM policy_versions WHERE id = :id"),
        {"id": policy_version_id},
    )
    later_policy = api_client.post(
        f"/api/v1/policies/{policy_doc_id}/versions",
        json={
            "version_number": 2,
            "policy_content": {**_policy_content(), "notes": "later"},
            "effective_from": "2027-06-01T00:00:00Z",
        },
    )
    assert later_policy.status_code == 201

    detail = api_client.get(f"/api/v1/decisions/{body['id']}")
    assert detail.json()["snapshot_sha256"] == original_hash
    assert detail.json()["outcome"] == original_outcome


def test_replay_match_and_unsupported(api_client: TestClient, db_session: Session) -> None:
    policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 13),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 14),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    decision_id = api_client.post(
        "/api/v1/decisions",
        json={
            "decision_key": f"D-{uuid4()}",
            "subject_key": "supplier:acme",
            "valid_at": "2027-01-15T00:00:00Z",
            "known_at": "2027-01-20T00:00:00Z",
            "policy_version_id": str(policy_version_id),
            "previous_assertion_id": str(previous),
            "proposed_assertion_id": str(proposed),
        },
    ).json()["id"]

    replay = api_client.post(f"/api/v1/decisions/{decision_id}/replay")
    assert replay.status_code == 200
    assert replay.json()["status"] == "match"
    assert replay.json()["original_decision_preserved"] is True

    # Force unsupported engine version (test DB user trigger disable).
    db_session.execute(
        text("ALTER TABLE decision_records DISABLE TRIGGER trg_decision_records_immutable")
    )
    db_session.execute(
        text(
            "UPDATE decision_records SET decision_engine_version = 'ancient_engine_v0' "
            "WHERE id = :id"
        ),
        {"id": decision_id},
    )
    db_session.execute(
        text("ALTER TABLE decision_records ENABLE TRIGGER trg_decision_records_immutable")
    )
    db_session.commit()
    db_session.expire_all()

    unsupported = api_client.post(f"/api/v1/decisions/{decision_id}/replay")
    assert unsupported.status_code == 200
    assert unsupported.json()["status"] == "unsupported_replay"
    # Original outcome column still present; decision row not deleted.
    assert db_session.get(DecisionRecord, decision_id) is not None


def test_replay_detects_divergent_output(
    api_client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 15),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 16),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    decision_id = UUID(
        api_client.post(
            "/api/v1/decisions",
            json={
                "decision_key": f"D-{uuid4()}",
                "subject_key": "supplier:acme",
                "valid_at": "2027-01-15T00:00:00Z",
                "known_at": "2027-01-20T00:00:00Z",
                "policy_version_id": str(policy_version_id),
                "previous_assertion_id": str(previous),
                "proposed_assertion_id": str(proposed),
            },
        ).json()["id"]
    )

    from afterfact.decisions import service as decision_service
    from afterfact.policies.rules import RuleEvaluation
    from afterfact.policies.schemas import DecisionOutcome

    def _bogus(*_args: Any, **_kwargs: Any) -> RuleEvaluation:
        return RuleEvaluation(
            outcome=DecisionOutcome.REVIEW_REQUIRED,
            reason_codes=["forced_divergence"],
            inputs={},
            outputs={},
        )

    monkeypatch.setattr(decision_service, "evaluate_with_engine", _bogus)
    result = replay_decision(db_session, decision_id)
    assert result.status == "divergent"
    assert result.matches_original is False
    assert db_session.get(DecisionRecord, decision_id).outcome == "PASS"


def test_reject_decision_mutation(api_client: TestClient, db_session: Session) -> None:
    policy_version_id = _seed_policy(api_client)
    previous = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 17),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    proposed = _assertion(
        db_session,
        source_version_id=_source_version(api_client, 18),
        subject="supplier:acme",
        predicate="bank_reference",
        value="BANK-A",
    )
    decision_id = api_client.post(
        "/api/v1/decisions",
        json={
            "decision_key": f"D-{uuid4()}",
            "subject_key": "supplier:acme",
            "valid_at": "2027-01-15T00:00:00Z",
            "known_at": "2027-01-20T00:00:00Z",
            "policy_version_id": str(policy_version_id),
            "previous_assertion_id": str(previous),
            "proposed_assertion_id": str(proposed),
        },
    ).json()["id"]

    with pytest.raises(DBAPIError):
        db_session.execute(
            text("UPDATE decision_records SET outcome = 'PASS' WHERE id = :id"),
            {"id": decision_id},
        )
        db_session.commit()
    db_session.rollback()
