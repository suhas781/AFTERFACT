"""Deterministic change-impact analysis and impact-case lifecycle."""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from afterfact.core.canonical import sha256_canonical
from afterfact.db.models import (
    ClaimAssertion,
    DecisionRecord,
    DecisionSnapshot,
    ImpactCase,
    ImpactCaseEvent,
    PolicyVersion,
)
from afterfact.decisions.service import SnapshotIntegrityError, verify_snapshot_integrity
from afterfact.impact.dependencies import (
    decisions_depending_on_claim,
    decisions_depending_on_policy_document,
    path_for_claim_decision,
    path_for_policy_decision,
)
from afterfact.impact.schemas import (
    ImpactAnalysisRequest,
    ImpactAnalysisResponse,
    ImpactCaseDetail,
    ImpactCaseEventCreate,
    ImpactCaseEventRead,
    ImpactCaseEventType,
    ImpactCaseSummary,
    ImpactClassification,
    TriggerType,
)

TERMINAL_STATUSES = frozenset({"dismissed", "resolved"})
ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "opened": frozenset({"review_started", "dismissed", "resolved", "reassessment_requested"}),
    "review_started": frozenset({"reassessment_requested", "dismissed", "resolved"}),
    "reassessment_requested": frozenset({"dismissed", "resolved", "review_started"}),
    "dismissed": frozenset(),
    "resolved": frozenset(),
}


class ImpactValidationError(ValueError):
    pass


class ImpactCaseNotFoundError(LookupError):
    pass


class ImpactTransitionError(ValueError):
    pass


def _range_contains(range_value: Any, instant: datetime) -> bool:
    """Closed-open containment using SQLAlchemy/psycopg Range semantics."""
    lower = range_value.lower
    upper = range_value.upper
    if lower is None:
        return False
    if instant < lower:
        return False
    if upper is None:
        return True
    return instant < upper


def _ranges_overlap(left: Any, right: Any) -> bool:
    """True when two closed-open timestamptz ranges overlap."""
    left_lower, left_upper = left.lower, left.upper
    right_lower, right_upper = right.lower, right.upper
    if left_lower is None or right_lower is None:
        return False
    # [a,b) overlaps [c,d) iff a < d (or d unbound) and c < b (or b unbound)
    left_before_right_end = left_upper is None or right_lower < left_upper
    right_before_left_end = right_upper is None or left_lower < right_upper
    return left_before_right_end and right_before_left_end


def _latest_status(events: list[ImpactCaseEvent]) -> str:
    if not events:
        return "opened"
    ordered = sorted(events, key=lambda item: item.created_at)
    return ordered[-1].event_type


def _fingerprint(
    *,
    decision_id: UUID,
    trigger_type: str,
    trigger_assertion_id: UUID | None,
    trigger_policy_version_id: UUID | None,
    classification: str,
    reason_codes: list[str],
) -> str:
    payload = {
        "decision_record_id": str(decision_id),
        "trigger_type": trigger_type,
        "trigger_assertion_id": str(trigger_assertion_id) if trigger_assertion_id else None,
        "trigger_policy_version_id": (
            str(trigger_policy_version_id) if trigger_policy_version_id else None
        ),
        "classification": classification,
        "reason_codes": sorted(reason_codes),
    }
    return sha256_canonical(payload)


def _load_decision_bundle(
    session: Session, decision_id: UUID
) -> tuple[DecisionRecord, DecisionSnapshot]:
    decision = session.scalar(
        select(DecisionRecord)
        .where(DecisionRecord.id == decision_id)
        .options(selectinload(DecisionRecord.snapshot))
    )
    if decision is None or decision.snapshot is None:
        raise ImpactValidationError(f"decision or snapshot missing: {decision_id}")
    ok, recomputed = verify_snapshot_integrity(decision.snapshot)
    if not ok:
        raise SnapshotIntegrityError(
            f"decision {decision_id} snapshot integrity failure "
            f"(stored={decision.snapshot.snapshot_sha256}, recomputed={recomputed})"
        )
    return decision, decision.snapshot


def _classify_assertion_change(
    *,
    trigger_type: TriggerType,
    decision: DecisionRecord,
    depended_assertion: ClaimAssertion,
    trigger_assertion: ClaimAssertion,
) -> tuple[ImpactClassification, list[str]]:
    valid_overlap = _range_contains(depended_assertion.valid_during, decision.valid_at)
    if not valid_overlap:
        return ImpactClassification.UNAFFECTED, ["valid_time_non_overlap"]

    # Change must be recorded after the decision's knowledge cutoff to matter for reassessment.
    trigger_recorded = trigger_assertion.recorded_during.lower
    if trigger_recorded is not None and trigger_recorded <= decision.known_at:
        return ImpactClassification.INFORMATIONAL, ["change_not_after_decision_known_at"]

    if trigger_type == TriggerType.ASSERTION_RETRACTION:
        return ImpactClassification.REASSESSMENT_REQUIRED, [
            "retracted_assertion_used_by_decision"
        ]

    if trigger_type in {
        TriggerType.ASSERTION_CORRECTION,
        TriggerType.ASSERTION_SUPERSESSION,
    }:
        return ImpactClassification.REASSESSMENT_REQUIRED, [
            "superseding_or_correcting_assertion_used_by_decision"
        ]

    return ImpactClassification.BLOCKED_PENDING_VERIFICATION, ["unclassified_assertion_change"]


def _classify_conflict(
    *,
    decision: DecisionRecord,
    depended_assertion: ClaimAssertion,
    conflicting: ClaimAssertion,
) -> tuple[ImpactClassification, list[str]]:
    if depended_assertion.subject_key != conflicting.subject_key:
        return ImpactClassification.UNAFFECTED, ["subject_mismatch"]
    if depended_assertion.predicate != conflicting.predicate:
        return ImpactClassification.UNAFFECTED, ["predicate_mismatch"]
    if not _ranges_overlap(depended_assertion.valid_during, conflicting.valid_during):
        return ImpactClassification.UNAFFECTED, ["valid_time_non_overlap"]
    conflict_recorded = conflicting.recorded_during.lower
    if conflict_recorded is not None and conflict_recorded <= decision.known_at:
        return ImpactClassification.INFORMATIONAL, ["conflict_known_at_or_before_decision"]
    # Conflicts coexist; suggest review, do not auto-invalidate.
    return ImpactClassification.REVIEW_SUGGESTED, ["conflicting_source_series"]


def _classify_policy_change(
    *,
    decision: DecisionRecord,
    prior_policy: PolicyVersion,
    new_policy: PolicyVersion,
) -> tuple[ImpactClassification, list[str]]:
    if prior_policy.policy_document_id != new_policy.policy_document_id:
        return ImpactClassification.UNAFFECTED, ["different_policy_document"]
    if prior_policy.id == new_policy.id:
        return ImpactClassification.UNAFFECTED, ["same_policy_version"]
    if new_policy.version_number <= prior_policy.version_number:
        return ImpactClassification.UNAFFECTED, ["not_a_newer_policy_version"]

    covers_decision = _range_contains(new_policy.effective_during, decision.valid_at)
    recorded_after = new_policy.recorded_at > decision.known_at

    if not covers_decision:
        return ImpactClassification.UNAFFECTED, ["policy_effective_time_non_overlap"]
    if not recorded_after:
        return ImpactClassification.INFORMATIONAL, ["policy_not_after_decision_known_at"]
    return ImpactClassification.REASSESSMENT_REQUIRED, [
        "newer_policy_version_covers_decision_valid_at"
    ]


def _persist_case(
    session: Session,
    *,
    decision: DecisionRecord,
    snapshot: DecisionSnapshot,
    trigger_type: TriggerType,
    trigger_assertion_id: UUID | None,
    trigger_policy_version_id: UUID | None,
    classification: ImpactClassification,
    reason_codes: list[str],
    dependency_path: list[dict[str, Any]],
) -> tuple[ImpactCase | None, str | None]:
    if classification == ImpactClassification.UNAFFECTED:
        return None, None

    fingerprint = _fingerprint(
        decision_id=decision.id,
        trigger_type=trigger_type.value,
        trigger_assertion_id=trigger_assertion_id,
        trigger_policy_version_id=trigger_policy_version_id,
        classification=classification.value,
        reason_codes=reason_codes,
    )
    existing = session.scalar(
        select(ImpactCase).where(ImpactCase.dedupe_fingerprint == fingerprint)
    )
    if existing is not None:
        return None, fingerprint

    case = ImpactCase(
        id=uuid4(),
        decision_record_id=decision.id,
        trigger_type=trigger_type.value,
        trigger_assertion_id=trigger_assertion_id,
        trigger_policy_version_id=trigger_policy_version_id,
        classification=classification.value,
        reason_codes=reason_codes,
        dependency_path=dependency_path,
        original_decision_hash=snapshot.snapshot_sha256,
        dedupe_fingerprint=fingerprint,
    )
    session.add(case)
    session.flush()
    session.add(
        ImpactCaseEvent(
            id=uuid4(),
            impact_case_id=case.id,
            event_type=ImpactCaseEventType.OPENED.value,
            actor_type="system",
            actor_reference="impact_analysis",
            event_payload={"reason_codes": reason_codes},
        )
    )
    return case, None


def run_impact_analysis(
    session: Session, request: ImpactAnalysisRequest
) -> ImpactAnalysisResponse:
    started = time.perf_counter()
    analysis_id = uuid4()
    notes: list[str] = []
    created: list[ImpactCase] = []
    duplicates: list[str] = []
    classification_counts: dict[str, int] = {}

    def _count(classification: ImpactClassification) -> None:
        classification_counts[classification.value] = (
            classification_counts.get(classification.value, 0) + 1
        )

    try:
        if request.trigger_type == TriggerType.POLICY_VERSION_CHANGE:
            assert request.trigger_policy_version_id is not None
            new_policy = session.get(PolicyVersion, request.trigger_policy_version_id)
            if new_policy is None:
                raise ImpactValidationError("trigger policy version not found")
            pairs = decisions_depending_on_policy_document(
                session, new_policy.policy_document_id
            )
            if not pairs:
                notes.append("no_decisions_depend_on_policy_document")
            for decision_id, prior_policy_id in pairs:
                decision, snapshot = _load_decision_bundle(session, decision_id)
                prior_policy = session.get(PolicyVersion, prior_policy_id)
                if prior_policy is None:
                    notes.append(f"missing_prior_policy:{prior_policy_id}")
                    continue
                classification, reasons = _classify_policy_change(
                    decision=decision, prior_policy=prior_policy, new_policy=new_policy
                )
                _count(classification)
                path = path_for_policy_decision(session, prior_policy_id, decision_id)
                if not path:
                    notes.append(f"missing_policy_dependency_edge:{prior_policy_id}:{decision_id}")
                # Include new policy node as terminal explanation edge metadata.
                path = [
                    *path,
                    {
                        "edge_type": "policy_version_successor",
                        "source_node_type": "policy_version",
                        "source_node_id": str(prior_policy_id),
                        "target_node_type": "policy_version",
                        "target_node_id": str(new_policy.id),
                        "dependency_role": "newer_version",
                        "relationship_id": str(new_policy.id),
                    },
                ]
                case, dup = _persist_case(
                    session,
                    decision=decision,
                    snapshot=snapshot,
                    trigger_type=request.trigger_type,
                    trigger_assertion_id=None,
                    trigger_policy_version_id=new_policy.id,
                    classification=classification,
                    reason_codes=reasons,
                    dependency_path=path,
                )
                if dup:
                    duplicates.append(dup)
                if case:
                    created.append(case)

        elif request.trigger_type == TriggerType.CONFLICTING_ASSERTION:
            assert request.trigger_assertion_id is not None
            conflicting = session.get(ClaimAssertion, request.trigger_assertion_id)
            if conflicting is None:
                raise ImpactValidationError("trigger assertion not found")
            # Find decisions that depend on other series' claims with same subject/predicate.
            candidates = session.execute(
                text(
                    """
                    SELECT DISTINCT de.decision_record_id AS decision_id, de.assertion_id
                    FROM decision_evidence de
                    JOIN claim_assertions ca ON ca.id = de.assertion_id
                    WHERE ca.subject_key = :subject_key
                      AND ca.predicate = :predicate
                      AND ca.assertion_series_id <> :series
                    """
                ),
                {
                    "subject_key": conflicting.subject_key,
                    "predicate": conflicting.predicate,
                    "series": conflicting.assertion_series_id,
                },
            )
            rows = list(candidates)
            if not rows:
                notes.append("no_candidate_decisions_for_conflict")
            for row in rows:
                decision, snapshot = _load_decision_bundle(session, row.decision_id)
                depended = session.get(ClaimAssertion, row.assertion_id)
                if depended is None:
                    notes.append(f"missing_depended_assertion:{row.assertion_id}")
                    continue
                classification, reasons = _classify_conflict(
                    decision=decision,
                    depended_assertion=depended,
                    conflicting=conflicting,
                )
                _count(classification)
                path = path_for_claim_decision(session, depended.id, decision.id)
                if not any(item.get("edge_type") == "claim_to_decision" for item in path):
                    notes.append(f"missing_claim_dependency_edge:{depended.id}:{decision.id}")
                path.append(
                    {
                        "edge_type": "conflict_with",
                        "source_node_type": "claim_assertion",
                        "source_node_id": str(depended.id),
                        "target_node_type": "claim_assertion",
                        "target_node_id": str(conflicting.id),
                        "dependency_role": "conflicting_series",
                        "relationship_id": str(conflicting.id),
                    }
                )
                case, dup = _persist_case(
                    session,
                    decision=decision,
                    snapshot=snapshot,
                    trigger_type=request.trigger_type,
                    trigger_assertion_id=conflicting.id,
                    trigger_policy_version_id=None,
                    classification=classification,
                    reason_codes=reasons,
                    dependency_path=path,
                )
                if dup:
                    duplicates.append(dup)
                if case:
                    created.append(case)

        else:
            # correction / supersession / retraction
            assert request.trigger_assertion_id is not None
            trigger_assertion = session.get(ClaimAssertion, request.trigger_assertion_id)
            if trigger_assertion is None:
                raise ImpactValidationError("trigger assertion not found")

            depended_id = request.related_assertion_id or request.trigger_assertion_id
            depended = session.get(ClaimAssertion, depended_id)
            if depended is None:
                raise ImpactValidationError("related/depended assertion not found")

            decision_ids = decisions_depending_on_claim(session, depended.id)
            if not decision_ids:
                notes.append("no_decisions_depend_on_assertion")
            for decision_id in decision_ids:
                decision, snapshot = _load_decision_bundle(session, decision_id)
                classification, reasons = _classify_assertion_change(
                    trigger_type=request.trigger_type,
                    decision=decision,
                    depended_assertion=depended,
                    trigger_assertion=trigger_assertion,
                )
                _count(classification)
                path = path_for_claim_decision(session, depended.id, decision.id)
                if not any(item.get("edge_type") == "claim_to_decision" for item in path):
                    notes.append(f"missing_claim_dependency_edge:{depended.id}:{decision_id}")
                if trigger_assertion.id != depended.id:
                    path.append(
                        {
                            "edge_type": "assertion_lifecycle",
                            "source_node_type": "claim_assertion",
                            "source_node_id": str(depended.id),
                            "target_node_type": "claim_assertion",
                            "target_node_id": str(trigger_assertion.id),
                            "dependency_role": request.trigger_type.value,
                            "relationship_id": str(trigger_assertion.id),
                        }
                    )
                case, dup = _persist_case(
                    session,
                    decision=decision,
                    snapshot=snapshot,
                    trigger_type=request.trigger_type,
                    trigger_assertion_id=trigger_assertion.id,
                    trigger_policy_version_id=None,
                    classification=classification,
                    reason_codes=reasons,
                    dependency_path=path,
                )
                if dup:
                    duplicates.append(dup)
                if case:
                    created.append(case)

        session.commit()
    except SnapshotIntegrityError:
        session.rollback()
        raise
    except ImpactValidationError:
        session.rollback()
        raise
    except IntegrityError as exc:
        session.rollback()
        raise ImpactValidationError("impact persistence conflict") from exc

    elapsed_ms = (time.perf_counter() - started) * 1000.0
    summaries = [
        ImpactCaseSummary(
            id=case.id,
            decision_record_id=case.decision_record_id,
            trigger_type=TriggerType(case.trigger_type),
            classification=ImpactClassification(case.classification),
            reason_codes=list(case.reason_codes),
            created_at=case.created_at,
            status="opened",
        )
        for case in created
    ]
    return ImpactAnalysisResponse(
        analysis_id=analysis_id,
        trigger_type=request.trigger_type,
        trigger_assertion_id=request.trigger_assertion_id,
        trigger_policy_version_id=request.trigger_policy_version_id,
        candidate_count=sum(classification_counts.values()),
        classification_counts=classification_counts,
        created_impact_case_ids=[case.id for case in created],
        skipped_duplicate_fingerprints=duplicates,
        cases=summaries,
        elapsed_ms=round(elapsed_ms, 3),
        notes=notes,
    )


def list_impact_cases(
    session: Session,
    *,
    classification: str | None = None,
    status: str | None = None,
    decision_id: UUID | None = None,
    trigger_type: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[ImpactCaseDetail]:
    limit = min(max(limit, 1), 200)
    offset = max(offset, 0)
    stmt = (
        select(ImpactCase)
        .options(selectinload(ImpactCase.events))
        .order_by(ImpactCase.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if classification:
        stmt = stmt.where(ImpactCase.classification == classification)
    if decision_id:
        stmt = stmt.where(ImpactCase.decision_record_id == decision_id)
    if trigger_type:
        stmt = stmt.where(ImpactCase.trigger_type == trigger_type)
    cases = list(session.scalars(stmt).all())
    details = [_case_detail(case) for case in cases]
    if status:
        details = [item for item in details if item.status == status]
    return details


def get_impact_case(session: Session, case_id: UUID) -> ImpactCaseDetail:
    case = session.scalar(
        select(ImpactCase)
        .where(ImpactCase.id == case_id)
        .options(selectinload(ImpactCase.events))
    )
    if case is None:
        raise ImpactCaseNotFoundError(str(case_id))
    return _case_detail(case)


def _case_detail(case: ImpactCase) -> ImpactCaseDetail:
    events = sorted(case.events, key=lambda item: item.created_at)
    return ImpactCaseDetail(
        id=case.id,
        decision_record_id=case.decision_record_id,
        trigger_type=TriggerType(case.trigger_type),
        trigger_assertion_id=case.trigger_assertion_id,
        trigger_policy_version_id=case.trigger_policy_version_id,
        classification=ImpactClassification(case.classification),
        reason_codes=list(case.reason_codes),
        dependency_path=list(case.dependency_path),
        original_decision_hash=case.original_decision_hash,
        dedupe_fingerprint=case.dedupe_fingerprint,
        created_at=case.created_at,
        status=_latest_status(events),
        events=[
            ImpactCaseEventRead(
                id=event.id,
                event_type=event.event_type,
                actor_type=event.actor_type,
                actor_reference=event.actor_reference,
                event_payload=dict(event.event_payload),
                created_at=event.created_at,
            )
            for event in events
        ],
    )


def add_impact_case_event(
    session: Session, case_id: UUID, payload: ImpactCaseEventCreate
) -> ImpactCaseDetail:
    if payload.event_type == ImpactCaseEventType.OPENED:
        raise ImpactTransitionError("opened is system-only")
    if payload.actor_type not in {"human", "system"}:
        raise ImpactValidationError("actor_type must be human or system")

    case = session.scalar(
        select(ImpactCase)
        .where(ImpactCase.id == case_id)
        .options(selectinload(ImpactCase.events))
    )
    if case is None:
        raise ImpactCaseNotFoundError(str(case_id))

    current = _latest_status(list(case.events))
    allowed = ALLOWED_TRANSITIONS.get(current, frozenset())
    if payload.event_type.value not in allowed:
        raise ImpactTransitionError(
            f"cannot transition from {current!r} to {payload.event_type.value!r}"
        )

    # Prevent exact repeated terminal/review spam: same event_type as latest is rejected.
    if case.events:
        latest = sorted(case.events, key=lambda item: item.created_at)[-1]
        if latest.event_type == payload.event_type.value:
            raise ImpactTransitionError("repeated identical event is not allowed")

    session.add(
        ImpactCaseEvent(
            id=uuid4(),
            impact_case_id=case.id,
            event_type=payload.event_type.value,
            actor_type=payload.actor_type,
            actor_reference=payload.actor_reference,
            event_payload=payload.event_payload,
        )
    )
    session.commit()
    return get_impact_case(session, case_id)
