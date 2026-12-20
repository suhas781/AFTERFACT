"""
Load an ATIB scenario into the dedicated benchmark database for AFTERFACT baseline.

Inserts sources/assertions/policies/decisions with scenario-controlled timestamps,
then invokes production ``run_impact_analysis``.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid5

from sqlalchemy import text
from sqlalchemy.orm import Session

from afterfact.core.canonical import sha256_canonical
from afterfact.db.models import (
    ClaimAssertion,
    ClaimAssertionEvent,
    DecisionEvidence,
    DecisionRecord,
    DecisionSnapshot,
    PolicyDocument,
    PolicyVersion,
    SourceDocument,
    SourceVersion,
)
from afterfact.impact.schemas import ImpactAnalysisRequest, TriggerType
from afterfact.impact.service import run_impact_analysis
from afterfact.temporal.ranges import closed_open_range
from benchmark.generator.ids import ATIB_NAMESPACE
from benchmark.generator.models import Scenario


def _uuid(value: str) -> UUID:
    return UUID(value)


def _event_id(scenario_id: str, role: str) -> UUID:
    return uuid5(ATIB_NAMESPACE, f"{scenario_id}:evt:{role}")


def materialize_and_analyse(session: Session, scenario: Scenario) -> dict[str, Any]:
    """
    Insert scenario rows and run production impact analysis.

    Returns mapping decision_id -> {classification, reason_codes, case_id?}.
    Candidates with no impact case are ``unaffected`` after successful analysis.
    """
    decision_ids = [UUID(d.decision_id) for d in scenario.decisions]
    assertion_ids = [UUID(a.assertion_id) for a in scenario.assertions]
    source_version_ids = [UUID(s.source_version_id) for s in scenario.sources]
    source_ids = [UUID(s.source_id) for s in scenario.sources]
    policy_version_ids = [UUID(p.policy_version_id) for p in scenario.policies]
    policy_doc_ids = list({UUID(p.policy_document_id) for p in scenario.policies})

    # Dedicated benchmark DB only: bypass append-only triggers for idempotent reload.
    session.execute(text("SET LOCAL session_replication_role = replica"))
    session.execute(
        text(
            "DELETE FROM impact_case_events WHERE impact_case_id IN "
            "(SELECT id FROM impact_cases WHERE decision_record_id = ANY(:ids))"
        ),
        {"ids": decision_ids},
    )
    session.execute(
        text("DELETE FROM impact_cases WHERE decision_record_id = ANY(:ids)"),
        {"ids": decision_ids},
    )
    session.execute(
        text("DELETE FROM decision_evidence WHERE decision_record_id = ANY(:ids)"),
        {"ids": decision_ids},
    )
    session.execute(
        text("DELETE FROM decision_snapshots WHERE decision_record_id = ANY(:ids)"),
        {"ids": decision_ids},
    )
    session.execute(
        text("DELETE FROM decision_records WHERE id = ANY(:ids)"),
        {"ids": decision_ids},
    )
    session.execute(
        text("DELETE FROM claim_assertion_events WHERE assertion_id = ANY(:ids)"),
        {"ids": assertion_ids},
    )
    session.execute(
        text("DELETE FROM claim_assertions WHERE id = ANY(:ids)"),
        {"ids": assertion_ids},
    )
    session.execute(
        text("DELETE FROM policy_versions WHERE id = ANY(:ids)"),
        {"ids": policy_version_ids},
    )
    session.execute(
        text("DELETE FROM policy_documents WHERE id = ANY(:ids)"),
        {"ids": policy_doc_ids},
    )
    session.execute(
        text("DELETE FROM source_versions WHERE id = ANY(:ids)"),
        {"ids": source_version_ids},
    )
    session.execute(
        text("DELETE FROM source_documents WHERE id = ANY(:ids)"),
        {"ids": source_ids},
    )
    session.execute(text("SET LOCAL session_replication_role = origin"))
    session.flush()

    for source in scenario.sources:
        session.add(
            SourceDocument(
                id=_uuid(source.source_id),
                source_type="other",
                display_name=source.display_name,
                external_reference=scenario.scenario_id,
                metadata_={"benchmark": True, "scenario_id": scenario.scenario_id},
            )
        )
        session.flush()
        session.add(
            SourceVersion(
                id=_uuid(source.source_version_id),
                source_document_id=_uuid(source.source_id),
                version_number=1,
                content_sha256=source.content_sha256,
                media_type="application/json",
                byte_size=len(source.content_text.encode("utf-8")),
                received_at=source.received_at,
                recorded_at=source.received_at,
                metadata_={"benchmark": True},
            )
        )
    session.flush()

    for policy in scenario.policies:
        doc_id = _uuid(policy.policy_document_id)
        if session.get(PolicyDocument, doc_id) is None:
            session.add(
                PolicyDocument(
                    id=doc_id,
                    policy_key=f"atib-{scenario.scenario_id}-{policy.policy_document_id[:8]}",
                    title=f"ATIB policy {scenario.scenario_id}",
                )
            )
            session.flush()
        content_hash = sha256_canonical(policy.content)
        session.add(
            PolicyVersion(
                id=_uuid(policy.policy_version_id),
                policy_document_id=doc_id,
                version_number=policy.version_number,
                policy_content=policy.content,
                content_sha256=content_hash,
                effective_during=closed_open_range(policy.effective_from, policy.effective_to),
                recorded_at=policy.recorded_at,
            )
        )
    session.flush()

    for assertion in scenario.assertions:
        session.add(
            ClaimAssertion(
                id=_uuid(assertion.assertion_id),
                assertion_series_id=_uuid(assertion.assertion_series_id),
                version_number=assertion.version_number,
                source_version_id=_uuid(assertion.source_version_id),
                subject_key=assertion.subject_key,
                predicate=assertion.predicate,
                object_value=assertion.object_value,
                valid_during=closed_open_range(assertion.valid_from, assertion.valid_to),
                recorded_during=closed_open_range(assertion.recorded_at, assertion.recorded_to),
                source_locator={"benchmark": True, "scenario_id": scenario.scenario_id},
                assertion_origin="import",
            )
        )
        session.flush()
        event_type = {
            "active": "asserted",
            "superseded": "superseded",
            "retracted": "retracted",
        }.get(assertion.status, "asserted")
        session.add(
            ClaimAssertionEvent(
                id=_event_id(scenario.scenario_id, f"as-{assertion.assertion_id}"),
                assertion_id=_uuid(assertion.assertion_id),
                related_assertion_id=(
                    _uuid(assertion.supersedes_assertion_id)
                    if assertion.supersedes_assertion_id
                    else None
                ),
                event_type=event_type,
                actor_type="import",
                actor_reference=scenario.scenario_id,
                event_payload={"status": assertion.status},
            )
        )
    session.flush()

    for decision in scenario.decisions:
        evidence_payload = []
        for assertion_id in decision.evidence_assertion_ids:
            assertion = next(a for a in scenario.assertions if a.assertion_id == assertion_id)
            evidence_payload.append(
                {
                    "assertion_id": assertion_id,
                    "source_version_id": assertion.source_version_id,
                    "evidence_role": "supporting",
                }
            )
        snapshot_content = {
            "snapshot_schema_version": "decision_snapshot_v1",
            "decision_id": decision.decision_id,
            "decision_key": decision.decision_key,
            "subject_key": decision.subject_key,
            "decision_type": "supplier_bank_reference_change",
            "outcome": decision.outcome,
            "valid_at": decision.valid_at.isoformat(),
            "known_at": decision.known_at.isoformat(),
            "decided_at": decision.decision_time.isoformat(),
            "policy_version_id": decision.policy_version_id,
            "evidence": evidence_payload,
            "assertion_ids": decision.evidence_assertion_ids,
            "benchmark": True,
            "scenario_id": scenario.scenario_id,
        }
        snap_hash = sha256_canonical(snapshot_content)
        session.add(
            DecisionRecord(
                id=_uuid(decision.decision_id),
                decision_key=decision.decision_key,
                subject_key=decision.subject_key,
                decision_type="supplier_bank_reference_change",
                outcome=decision.outcome,
                valid_at=decision.valid_at,
                known_at=decision.known_at,
                policy_version_id=_uuid(decision.policy_version_id),
                decision_engine_version="bank_change_v1",
                decided_at=decision.decision_time,
                recorded_at=decision.decision_time,
            )
        )
        session.flush()
        session.add(
            DecisionSnapshot(
                id=_event_id(scenario.scenario_id, f"snap-{decision.decision_id}"),
                decision_record_id=_uuid(decision.decision_id),
                snapshot_schema_version="decision_snapshot_v1",
                snapshot_content=snapshot_content,
                snapshot_sha256=snap_hash,
            )
        )
        for order, assertion_id in enumerate(decision.evidence_assertion_ids):
            assertion = next(a for a in scenario.assertions if a.assertion_id == assertion_id)
            session.add(
                DecisionEvidence(
                    id=_event_id(
                        scenario.scenario_id, f"ev-{decision.decision_id}-{order}"
                    ),
                    decision_record_id=_uuid(decision.decision_id),
                    assertion_id=_uuid(assertion_id),
                    source_version_id=_uuid(assertion.source_version_id),
                    evidence_role="supporting",
                    evidence_order=order + 1,
                )
            )
    session.commit()

    event = scenario.changed_fact
    request = ImpactAnalysisRequest(
        trigger_type=TriggerType(event.trigger_type),
        trigger_assertion_id=(
            _uuid(event.trigger_assertion_id) if event.trigger_assertion_id else None
        ),
        related_assertion_id=(
            _uuid(event.related_assertion_id) if event.related_assertion_id else None
        ),
        trigger_policy_version_id=(
            _uuid(event.trigger_policy_version_id) if event.trigger_policy_version_id else None
        ),
    )
    response = run_impact_analysis(session, request)

    by_decision: dict[str, dict[str, Any]] = {}
    for case in response.cases:
        by_decision[str(case.decision_record_id)] = {
            "classification": case.classification.value,
            "reason_codes": list(case.reason_codes),
            "case_id": str(case.id),
        }
    for did in scenario.candidate_decision_ids:
        if did not in by_decision:
            by_decision[did] = {
                "classification": "unaffected",
                "reason_codes": ["no_impact_case_after_analysis"],
                "case_id": None,
            }
    return {
        "by_decision": by_decision,
        "analysis_id": str(response.analysis_id),
        "elapsed_ms": response.elapsed_ms,
        "notes": list(response.notes),
        "classification_counts": dict(response.classification_counts),
    }
