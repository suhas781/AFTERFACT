"""Atomic decision creation, reconstruction, and deterministic replay."""

from __future__ import annotations

import os
import subprocess
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from afterfact import __version__ as app_version
from afterfact.core.canonical import sha256_canonical
from afterfact.db.models import (
    ClaimAssertion,
    DecisionEvidence,
    DecisionRecord,
    DecisionSnapshot,
    PolicyVersion,
    SourceVersion,
)
from afterfact.decisions.schemas import (
    DecisionCreateRequest,
    DecisionDetail,
    DecisionEvidenceRead,
    DecisionSummary,
    ReconstructionResponse,
    ReplayResponse,
)
from afterfact.policies.rules import (
    DECISION_ENGINE_VERSION,
    SNAPSHOT_SCHEMA_VERSION,
    SUPPORTED_ENGINE_VERSIONS,
    RuleEvidenceView,
    evaluate_with_engine,
)
from afterfact.policies.schemas import DecisionOutcome, PolicyContent
from afterfact.temporal.assertions import fetch_transaction_timestamp
from afterfact.temporal.queries import get_assertions_as_of
from afterfact.temporal.ranges import ensure_aware_utc


class DecisionNotFoundError(LookupError):
    pass


class DecisionValidationError(ValueError):
    pass


class SnapshotIntegrityError(ValueError):
    pass


def _git_commit() -> str | None:
    env_commit = os.environ.get("GIT_COMMIT") or os.environ.get("SOURCE_COMMIT")
    if env_commit:
        return env_commit.strip() or None
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
            timeout=2,
        )
        if result.returncode == 0:
            return result.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None
    return None


def _load_assertion(session: Session, assertion_id: UUID) -> ClaimAssertion:
    assertion = session.get(ClaimAssertion, assertion_id)
    if assertion is None:
        raise DecisionValidationError(f"assertion not found: {assertion_id}")
    return assertion


def _as_rule_view(assertion: ClaimAssertion, role: str) -> RuleEvidenceView:
    return RuleEvidenceView(
        assertion_id=str(assertion.id),
        source_version_id=str(assertion.source_version_id),
        predicate=assertion.predicate,
        object_value=dict(assertion.object_value),
        role=role,
    )


def _resolve_role_assertions(
    session: Session,
    *,
    subject_key: str,
    valid_at: datetime,
    known_at: datetime,
    policy: PolicyContent,
    request: DecisionCreateRequest,
) -> tuple[list[RuleEvidenceView], list[ClaimAssertion], list[tuple[str, ClaimAssertion]]]:
    """Resolve evidence either from explicit IDs or bitemporal as-of query."""
    links: list[tuple[str, ClaimAssertion]] = []

    if request.previous_assertion_id or request.proposed_assertion_id:
        previous: list[RuleEvidenceView] = []
        proposed: list[RuleEvidenceView] = []
        verification: list[RuleEvidenceView] = []
        if request.previous_assertion_id:
            assertion = _load_assertion(session, request.previous_assertion_id)
            previous = [_as_rule_view(assertion, "previous_bank_reference")]
            links.append(("previous_bank_reference", assertion))
        if request.proposed_assertion_id:
            assertion = _load_assertion(session, request.proposed_assertion_id)
            proposed = [_as_rule_view(assertion, "proposed_bank_reference")]
            links.append(("proposed_bank_reference", assertion))
        if request.independent_verification_assertion_id:
            assertion = _load_assertion(session, request.independent_verification_assertion_id)
            verification = [_as_rule_view(assertion, "independent_verification")]
            links.append(("independent_verification", assertion))
        return previous + proposed + verification, [a for _, a in links], links

    visible = get_assertions_as_of(
        session, valid_at=valid_at, known_at=known_at, subject_key=subject_key
    )
    previous_assertions = [a for a in visible if a.predicate == policy.bank_predicate]
    # When multiple bank claims exist for the same subject at as-of, treat as conflicting.
    verification_assertions = [
        a for a in visible if a.predicate == policy.independent_verification_predicate
    ]

    # Heuristic for auto mode: oldest bank claim = previous, newest = proposed when two exist.
    previous_claims: list[RuleEvidenceView] = []
    proposed_claims: list[RuleEvidenceView] = []
    if len(previous_assertions) == 1:
        previous_claims = [_as_rule_view(previous_assertions[0], "previous_bank_reference")]
        proposed_claims = [_as_rule_view(previous_assertions[0], "proposed_bank_reference")]
        links.append(("previous_bank_reference", previous_assertions[0]))
        links.append(("proposed_bank_reference", previous_assertions[0]))
    elif len(previous_assertions) >= 2:
        ordered = sorted(previous_assertions, key=lambda item: item.created_at)
        previous_claims = [_as_rule_view(ordered[0], "previous_bank_reference")]
        proposed_claims = [_as_rule_view(ordered[-1], "proposed_bank_reference")]
        links.append(("previous_bank_reference", ordered[0]))
        links.append(("proposed_bank_reference", ordered[-1]))

    verification_claims = [
        _as_rule_view(item, "independent_verification") for item in verification_assertions
    ]
    for item in verification_assertions:
        links.append(("independent_verification", item))

    all_views = previous_claims + proposed_claims + verification_claims
    return all_views, [assertion for _, assertion in links], links


def build_snapshot_content(
    *,
    decision: DecisionRecord,
    policy_version: PolicyVersion,
    evaluation_inputs: dict[str, Any],
    evaluation_outputs: dict[str, Any],
    reason_codes: list[str],
    evidence_payload: list[dict[str, Any]],
    git_commit: str | None,
) -> dict[str, Any]:
    return {
        "snapshot_schema_version": SNAPSHOT_SCHEMA_VERSION,
        "decision_id": str(decision.id),
        "decision_key": decision.decision_key,
        "subject_key": decision.subject_key,
        "decision_type": decision.decision_type,
        "outcome": decision.outcome,
        "valid_at": decision.valid_at.isoformat(),
        "known_at": decision.known_at.isoformat(),
        "decided_at": decision.decided_at.isoformat(),
        "policy_version_id": str(policy_version.id),
        "policy_content_hash": policy_version.content_sha256,
        "policy_content": policy_version.policy_content,
        "decision_engine_version": decision.decision_engine_version,
        "application_version": app_version,
        "git_commit": git_commit,
        "rule_evaluation_inputs": evaluation_inputs,
        "rule_evaluation_output": {
            "outcome": decision.outcome,
            "reason_codes": reason_codes,
            "outputs": evaluation_outputs,
        },
        "evidence": evidence_payload,
        "assertion_ids": [item["assertion_id"] for item in evidence_payload],
        "source_version_ids": [item["source_version_id"] for item in evidence_payload],
    }


def create_decision(session: Session, request: DecisionCreateRequest) -> DecisionDetail:
    """Create decision + snapshot + evidence links atomically. Outcome is server-calculated."""
    valid_at = ensure_aware_utc(request.valid_at)
    known_at = ensure_aware_utc(request.known_at)

    policy_version = session.get(PolicyVersion, request.policy_version_id)
    if policy_version is None:
        raise DecisionValidationError("policy version not found")

    policy = PolicyContent.model_validate(policy_version.policy_content)
    views, _assertions, links = _resolve_role_assertions(
        session,
        subject_key=request.subject_key,
        valid_at=valid_at,
        known_at=known_at,
        policy=policy,
        request=request,
    )
    previous = [v for v in views if v.role == "previous_bank_reference"]
    proposed = [v for v in views if v.role == "proposed_bank_reference"]
    verification = [v for v in views if v.role == "independent_verification"]

    evaluation = evaluate_with_engine(
        DECISION_ENGINE_VERSION,
        policy,
        subject_key=request.subject_key,
        previous_claims=previous,
        proposed_claims=proposed,
        verification_claims=verification,
    )

    txn_time = fetch_transaction_timestamp(session)
    git_commit = _git_commit()
    decision = DecisionRecord(
        id=uuid4(),
        decision_key=request.decision_key,
        subject_key=request.subject_key,
        decision_type=request.decision_type.value,
        outcome=evaluation.outcome.value,
        valid_at=valid_at,
        known_at=known_at,
        policy_version_id=policy_version.id,
        decision_engine_version=DECISION_ENGINE_VERSION,
        decided_at=txn_time,
        recorded_at=txn_time,
    )

    try:
        session.add(decision)
        session.flush()

        evidence_payload: list[dict[str, Any]] = []
        seen: set[tuple[UUID, str]] = set()
        order = 1
        for role, assertion in links:
            key = (assertion.id, role)
            if key in seen:
                continue
            seen.add(key)
            source = session.get(SourceVersion, assertion.source_version_id)
            if source is None:
                raise DecisionValidationError("source version missing for assertion")
            session.add(
                DecisionEvidence(
                    id=uuid4(),
                    decision_record_id=decision.id,
                    assertion_id=assertion.id,
                    source_version_id=assertion.source_version_id,
                    evidence_role=role,
                    evidence_order=order,
                )
            )
            evidence_payload.append(
                {
                    "assertion_id": str(assertion.id),
                    "source_version_id": str(assertion.source_version_id),
                    "evidence_role": role,
                    "evidence_order": order,
                    "predicate": assertion.predicate,
                    "object_value": dict(assertion.object_value),
                    "source_locator": dict(assertion.source_locator),
                    "content_sha256": source.content_sha256,
                }
            )
            order += 1

        snapshot_content = build_snapshot_content(
            decision=decision,
            policy_version=policy_version,
            evaluation_inputs=evaluation.inputs,
            evaluation_outputs=evaluation.outputs,
            reason_codes=evaluation.reason_codes,
            evidence_payload=evidence_payload,
            git_commit=git_commit,
        )
        digest = sha256_canonical(snapshot_content)
        session.add(
            DecisionSnapshot(
                id=uuid4(),
                decision_record_id=decision.id,
                snapshot_schema_version=SNAPSHOT_SCHEMA_VERSION,
                snapshot_content=snapshot_content,
                snapshot_sha256=digest,
            )
        )
        session.commit()
    except DecisionValidationError:
        session.rollback()
        raise
    except IntegrityError as exc:
        session.rollback()
        raise DecisionValidationError("decision persistence conflict") from exc

    return get_decision_detail(session, decision.id)


def list_decisions(session: Session) -> list[DecisionSummary]:
    rows = session.scalars(select(DecisionRecord).order_by(DecisionRecord.recorded_at.desc())).all()
    return [
        DecisionSummary(
            id=row.id,
            decision_key=row.decision_key,
            subject_key=row.subject_key,
            decision_type=row.decision_type,
            outcome=DecisionOutcome(row.outcome),
            valid_at=row.valid_at,
            known_at=row.known_at,
            policy_version_id=row.policy_version_id,
            decision_engine_version=row.decision_engine_version,
            decided_at=row.decided_at,
            recorded_at=row.recorded_at,
        )
        for row in rows
    ]


def _detail_from_loaded(
    decision: DecisionRecord,
    snapshot: DecisionSnapshot,
    policy_version: PolicyVersion,
    evidence_rows: list[DecisionEvidence],
) -> DecisionDetail:
    content = snapshot.snapshot_content
    evidence_by_assertion = {
        item["assertion_id"]: item for item in content.get("evidence", []) if "assertion_id" in item
    }
    evidence_read: list[DecisionEvidenceRead] = []
    for link in sorted(evidence_rows, key=lambda item: item.evidence_order):
        snap_item = evidence_by_assertion.get(str(link.assertion_id), {})
        evidence_read.append(
            DecisionEvidenceRead(
                assertion_id=link.assertion_id,
                source_version_id=link.source_version_id,
                evidence_role=link.evidence_role,
                evidence_order=link.evidence_order,
                predicate=snap_item.get("predicate"),
                object_value=snap_item.get("object_value"),
            )
        )
    return DecisionDetail(
        id=decision.id,
        decision_key=decision.decision_key,
        subject_key=decision.subject_key,
        decision_type=decision.decision_type,
        outcome=DecisionOutcome(decision.outcome),
        valid_at=decision.valid_at,
        known_at=decision.known_at,
        policy_version_id=decision.policy_version_id,
        decision_engine_version=decision.decision_engine_version,
        decided_at=decision.decided_at,
        recorded_at=decision.recorded_at,
        policy_content_hash=policy_version.content_sha256,
        snapshot_sha256=snapshot.snapshot_sha256,
        snapshot_schema_version=snapshot.snapshot_schema_version,
        rule_results=content.get("rule_evaluation_output", {}),
        evidence=evidence_read,
        application_version=content.get("application_version"),
        git_commit=content.get("git_commit"),
    )


def get_decision_detail(session: Session, decision_id: UUID) -> DecisionDetail:
    stmt = (
        select(DecisionRecord)
        .where(DecisionRecord.id == decision_id)
        .options(
            selectinload(DecisionRecord.snapshot),
            selectinload(DecisionRecord.evidence_links),
        )
    )
    decision = session.scalar(stmt)
    if decision is None or decision.snapshot is None:
        raise DecisionNotFoundError(str(decision_id))
    policy_version = session.get(PolicyVersion, decision.policy_version_id)
    if policy_version is None:
        raise DecisionNotFoundError(f"policy missing for decision {decision_id}")
    return _detail_from_loaded(
        decision, decision.snapshot, policy_version, list(decision.evidence_links)
    )


def verify_snapshot_integrity(snapshot: DecisionSnapshot) -> tuple[bool, str]:
    recomputed = sha256_canonical(snapshot.snapshot_content)
    return recomputed == snapshot.snapshot_sha256, recomputed


def reconstruct_decision(session: Session, decision_id: UUID) -> ReconstructionResponse:
    detail = get_decision_detail(session, decision_id)
    decision = session.scalar(
        select(DecisionRecord)
        .where(DecisionRecord.id == decision_id)
        .options(selectinload(DecisionRecord.snapshot))
    )
    assert decision is not None and decision.snapshot is not None
    ok, recomputed = verify_snapshot_integrity(decision.snapshot)
    if not ok:
        raise SnapshotIntegrityError(
            f"snapshot hash mismatch: stored={decision.snapshot.snapshot_sha256} "
            f"recomputed={recomputed}"
        )
    return ReconstructionResponse(
        decision_id=decision_id,
        integrity_ok=True,
        stored_snapshot_sha256=decision.snapshot.snapshot_sha256,
        recomputed_snapshot_sha256=recomputed,
        historical_decision=detail,
        snapshot_content=decision.snapshot.snapshot_content,
    )


def _views_from_snapshot_evidence(
    evidence: list[dict[str, Any]], role: str
) -> list[RuleEvidenceView]:
    return [
        RuleEvidenceView(
            assertion_id=item["assertion_id"],
            source_version_id=item["source_version_id"],
            predicate=item.get("predicate", ""),
            object_value=dict(item.get("object_value") or {}),
            role=role,
        )
        for item in evidence
        if item.get("evidence_role") == role
    ]


def replay_decision(session: Session, decision_id: UUID) -> ReplayResponse:
    decision = session.scalar(
        select(DecisionRecord)
        .where(DecisionRecord.id == decision_id)
        .options(selectinload(DecisionRecord.snapshot))
    )
    if decision is None or decision.snapshot is None:
        raise DecisionNotFoundError(str(decision_id))

    ok, recomputed = verify_snapshot_integrity(decision.snapshot)
    if not ok:
        raise SnapshotIntegrityError(
            f"snapshot hash mismatch before replay: stored={decision.snapshot.snapshot_sha256} "
            f"recomputed={recomputed}"
        )

    engine_version = decision.decision_engine_version
    if engine_version not in SUPPORTED_ENGINE_VERSIONS:
        return ReplayResponse(
            decision_id=decision_id,
            status="unsupported_replay",
            original_outcome=decision.outcome,
            detail=(
                f"Decision engine version {engine_version!r} "
                "is not available for deterministic replay."
            ),
            original_decision_preserved=True,
        )

    content = decision.snapshot.snapshot_content
    policy = PolicyContent.model_validate(content["policy_content"])
    evidence = list(content.get("evidence") or [])
    evaluation = evaluate_with_engine(
        engine_version,
        policy,
        subject_key=decision.subject_key,
        previous_claims=_views_from_snapshot_evidence(evidence, "previous_bank_reference"),
        proposed_claims=_views_from_snapshot_evidence(evidence, "proposed_bank_reference"),
        verification_claims=_views_from_snapshot_evidence(evidence, "independent_verification"),
    )
    matches = evaluation.outcome.value == decision.outcome
    return ReplayResponse(
        decision_id=decision_id,
        status="match" if matches else "divergent",
        original_outcome=decision.outcome,
        replayed_outcome=evaluation.outcome.value,
        matches_original=matches,
        detail="Deterministic replay compared against stored outcome; original decision unchanged.",
        original_decision_preserved=True,
    )
