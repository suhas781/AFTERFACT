#!/usr/bin/env python3
"""Seed synthetic demo data for UI live verification (Task 0009).

Creates sources, claim assertions, a decision, a late correction, and an impact case
against the live API/database. All entities are synthetic.

Usage (from Compose):
  docker compose run --rm api python scripts/seed_ui_demo.py
"""

from __future__ import annotations

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import httpx
from sqlalchemy.orm import Session

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "apps" / "api"))

from afterfact.db.session import get_session_factory, reset_engine  # noqa: E402
from afterfact.temporal.assertions import (  # noqa: E402
    AssertionCreate,
    create_initial_assertion,
    supersede_assertion,
)


def _api() -> str:
    return os.environ.get("SEED_API_BASE", "http://api:8000").rstrip("/")


def _sha(n: int) -> str:
    return f"{n:064x}"


def _post(client: httpx.Client, path: str, payload: dict) -> dict:
    response = client.post(path, json=payload)
    response.raise_for_status()
    return response.json()


def _source_version(client: httpx.Client, n: int) -> str:
    source = _post(
        client,
        "/api/v1/sources",
        {"source_type": "pdf", "display_name": f"UI Demo Source {n}"},
    )
    version = _post(
        client,
        f"/api/v1/sources/{source['id']}/versions",
        {
            "version_number": 1,
            "content_sha256": _sha(900 + n),
            "media_type": "application/pdf",
            "byte_size": 128,
            "received_at": "2027-01-04T10:00:00Z",
        },
    )
    return version["id"]


def _assertion(
    session: Session,
    *,
    source_version_id: UUID,
    subject: str,
    predicate: str,
    value: str,
):
    assertion = create_initial_assertion(
        session,
        AssertionCreate(
            assertion_series_id=uuid4(),
            version_number=1,
            source_version_id=source_version_id,
            subject_key=subject,
            predicate=predicate,
            object_value={"value": value},
            valid_from=datetime(2027, 1, 1, tzinfo=UTC),
            valid_to=None,
            source_locator={"page": 1, "demo": True},
            assertion_origin="human",
        ),
    )
    session.commit()
    return assertion


def main() -> int:
    reset_engine()
    factory = get_session_factory()
    base = _api()
    subject = "supplier:ui-demo"

    with httpx.Client(base_url=base, timeout=30.0) as client:
        health = client.get("/health/ready")
        health.raise_for_status()

        policy = _post(
            client,
            "/api/v1/policies",
            {"policy_key": f"ui-demo-pol-{uuid4().hex[:8]}", "title": "UI demo bank policy"},
        )
        policy_version = _post(
            client,
            f"/api/v1/policies/{policy['id']}/versions",
            {
                "version_number": 1,
                "policy_content": {
                    "rule_id": "require_independent_bank_change_verification",
                    "rule_version": "1",
                    "bank_predicate": "bank_reference",
                    "independent_verification_predicate": "bank_reference_independent_verification",
                },
                "effective_from": "2027-01-01T00:00:00Z",
            },
        )

        sv1 = UUID(_source_version(client, 1))
        sv2 = UUID(_source_version(client, 2))
        sv3 = UUID(_source_version(client, 3))
        sv4 = UUID(_source_version(client, 4))

        with factory() as session:
            previous = _assertion(
                session,
                source_version_id=sv1,
                subject=subject,
                predicate="bank_reference",
                value="BANK-REF-OLD",
            )
            proposed = _assertion(
                session,
                source_version_id=sv2,
                subject=subject,
                predicate="bank_reference",
                value="BANK-REF-NEW",
            )
            verification = _assertion(
                session,
                source_version_id=sv3,
                subject=subject,
                predicate="bank_reference_independent_verification",
                value="YES",
            )

            decision = _post(
                client,
                "/api/v1/decisions",
                {
                    "decision_key": f"UI-DEMO-{uuid4().hex[:8]}",
                    "subject_key": subject,
                    "decision_type": "supplier_bank_reference_change",
                    "valid_at": "2027-01-15T00:00:00Z",
                    "known_at": "2020-01-20T00:00:00Z",
                    "policy_version_id": policy_version["id"],
                    "previous_assertion_id": str(previous.id),
                    "proposed_assertion_id": str(proposed.id),
                    "independent_verification_assertion_id": str(verification.id),
                },
            )

            correction = supersede_assertion(
                session,
                previous_assertion_id=previous.id,
                successor=AssertionCreate(
                    assertion_series_id=previous.assertion_series_id,
                    version_number=previous.version_number + 1,
                    source_version_id=sv4,
                    subject_key=previous.subject_key,
                    predicate=previous.predicate,
                    object_value={"value": "BANK-REF-OLD-CORRECTED"},
                    valid_from=previous.valid_during.lower,
                    valid_to=previous.valid_during.upper,
                    source_locator={"page": 1, "demo": True},
                    assertion_origin="human",
                ),
            )
            session.commit()

            analysis = _post(
                client,
                "/api/v1/impact-analysis",
                {
                    "trigger_type": "assertion_correction",
                    "trigger_assertion_id": str(correction.successor.id),
                    "related_assertion_id": str(previous.id),
                },
            )

        timeline = client.get("/api/v1/timeline", params={"subject": subject})
        timeline.raise_for_status()
        cases = client.get("/api/v1/impact-cases")
        cases.raise_for_status()

    report = {
        "label": "SYNTHETIC UI DEMO SEED — not production customer data",
        "subject_key": subject,
        "decision_id": decision["id"],
        "decision_key": decision["decision_key"],
        "decision_outcome": decision["outcome"],
        "impact_case_ids": analysis.get("created_impact_case_ids", []),
        "timeline_total_for_subject": timeline.json()["total"],
        "impact_cases_listed": len(cases.json()),
    }
    out = REPO / "docs" / "assets" / "ui" / "seed_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
