"""Policy versioning and bank-change rule tests."""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from afterfact.policies.rules import RuleEvidenceView, evaluate_independent_bank_change
from afterfact.policies.schemas import DecisionOutcome, PolicyContent


def _policy_body() -> dict:
    return {
        "rule_id": "require_independent_bank_change_verification",
        "rule_version": "1",
        "bank_predicate": "bank_reference",
        "independent_verification_predicate": "bank_reference_independent_verification",
    }


def test_register_policy_versions(api_client: TestClient) -> None:
    created = api_client.post(
        "/api/v1/policies",
        json={"policy_key": "supplier_bank_change", "title": "Bank change policy"},
    )
    assert created.status_code == 201
    policy_id = created.json()["id"]

    v1 = api_client.post(
        f"/api/v1/policies/{policy_id}/versions",
        json={
            "version_number": 1,
            "policy_content": _policy_body(),
            "effective_from": "2027-01-01T00:00:00Z",
        },
    )
    assert v1.status_code == 201
    assert len(v1.json()["content_sha256"]) == 64

    v2 = api_client.post(
        f"/api/v1/policies/{policy_id}/versions",
        json={
            "version_number": 2,
            "policy_content": {**_policy_body(), "notes": "tightened"},
            "effective_from": "2027-02-01T00:00:00Z",
        },
    )
    assert v2.status_code == 201

    detail = api_client.get(f"/api/v1/policies/{policy_id}")
    assert [v["version_number"] for v in detail.json()["versions"]] == [1, 2]


def test_reject_duplicate_policy_version(api_client: TestClient) -> None:
    policy_id = api_client.post(
        "/api/v1/policies",
        json={"policy_key": f"dup-{uuid4()}", "title": "Dup"},
    ).json()["id"]
    payload = {
        "version_number": 1,
        "policy_content": _policy_body(),
        "effective_from": "2027-01-01T00:00:00Z",
    }
    assert (
        api_client.post(f"/api/v1/policies/{policy_id}/versions", json=payload).status_code == 201
    )
    assert (
        api_client.post(f"/api/v1/policies/{policy_id}/versions", json=payload).status_code == 409
    )


def test_reject_policy_version_mutation(api_client: TestClient, db_session: Session) -> None:
    policy_id = api_client.post(
        "/api/v1/policies",
        json={"policy_key": f"imm-{uuid4()}", "title": "Immutable"},
    ).json()["id"]
    version_id = api_client.post(
        f"/api/v1/policies/{policy_id}/versions",
        json={
            "version_number": 1,
            "policy_content": _policy_body(),
            "effective_from": "2027-01-01T00:00:00Z",
        },
    ).json()["id"]

    with pytest.raises(DBAPIError):
        db_session.execute(
            text("UPDATE policy_versions SET version_number = 99 WHERE id = :id"),
            {"id": version_id},
        )
        db_session.commit()
    db_session.rollback()

    with pytest.raises(DBAPIError):
        db_session.execute(text("DELETE FROM policy_versions WHERE id = :id"), {"id": version_id})
        db_session.commit()
    db_session.rollback()


def _claim(value: str, role: str) -> RuleEvidenceView:
    return RuleEvidenceView(
        assertion_id=str(uuid4()),
        source_version_id=str(uuid4()),
        predicate="bank_reference",
        object_value={"value": value},
        role=role,
    )


def test_bank_change_rule_outcomes() -> None:
    policy = PolicyContent.model_validate(_policy_body())

    unchanged = evaluate_independent_bank_change(
        policy,
        subject_key="supplier:1",
        previous_claims=[_claim("BANK-A", "previous_bank_reference")],
        proposed_claims=[_claim("BANK-A", "proposed_bank_reference")],
        verification_claims=[],
    )
    assert unchanged.outcome == DecisionOutcome.PASS

    missing_verification = evaluate_independent_bank_change(
        policy,
        subject_key="supplier:1",
        previous_claims=[_claim("BANK-A", "previous_bank_reference")],
        proposed_claims=[_claim("BANK-B", "proposed_bank_reference")],
        verification_claims=[],
    )
    assert missing_verification.outcome == DecisionOutcome.REVIEW_REQUIRED

    verified = evaluate_independent_bank_change(
        policy,
        subject_key="supplier:1",
        previous_claims=[_claim("BANK-A", "previous_bank_reference")],
        proposed_claims=[_claim("BANK-B", "proposed_bank_reference")],
        verification_claims=[
            RuleEvidenceView(
                assertion_id=str(uuid4()),
                source_version_id=str(uuid4()),
                predicate="bank_reference_independent_verification",
                object_value={"value": "BANK-B"},
                role="independent_verification",
            )
        ],
    )
    assert verified.outcome == DecisionOutcome.PASS

    insufficient = evaluate_independent_bank_change(
        policy,
        subject_key="supplier:1",
        previous_claims=[],
        proposed_claims=[_claim("BANK-B", "proposed_bank_reference")],
        verification_claims=[],
    )
    assert insufficient.outcome == DecisionOutcome.INSUFFICIENT_EVIDENCE
