"""Read-only aggregation of investigation timeline events."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from afterfact.db.models import (
    ClaimAssertion,
    ClaimAssertionEvent,
    DecisionRecord,
    ImpactCase,
    PolicyDocument,
    PolicyVersion,
    SourceDocument,
    SourceExtraction,
    SourceVersion,
)
from afterfact.timeline.schemas import TimelineEvent, TimelineResponse


def _range_bounds(value: Any) -> tuple[datetime | None, datetime | None]:
    if value is None:
        return None, None
    lower = getattr(value, "lower", None)
    upper = getattr(value, "upper", None)
    return lower, upper


def _within_recorded_window(
    recorded: datetime | None,
    *,
    recorded_from: datetime | None,
    recorded_to: datetime | None,
) -> bool:
    if recorded is None:
        return False
    if recorded_from is not None and recorded < recorded_from:
        return False
    if recorded_to is not None and recorded >= recorded_to:
        return False
    return True


def _subject_ok(subject: str | None, needle: str | None) -> bool:
    if not needle:
        return True
    if subject is None:
        return False
    return needle.lower() in subject.lower()


def build_timeline(
    session: Session,
    *,
    subject: str | None = None,
    recorded_from: datetime | None = None,
    recorded_to: datetime | None = None,
    limit: int = 200,
) -> TimelineResponse:
    events: list[TimelineEvent] = []

    # Source registration
    for doc in session.scalars(select(SourceDocument)).all():
        if not _within_recorded_window(
            doc.created_at, recorded_from=recorded_from, recorded_to=recorded_to
        ):
            continue
        events.append(
            TimelineEvent(
                id=f"source_registration:{doc.id}",
                event_type="source_registration",
                title=f"Source registered: {doc.display_name}",
                subject_key=None,
                recorded_at=doc.created_at,
                sort_at=doc.created_at,
                related_entity_id=doc.id,
                summary={
                    "source_type": doc.source_type,
                    "display_name": doc.display_name,
                },
            )
        )

    # Source version received
    for version in session.scalars(select(SourceVersion)).all():
        if not _within_recorded_window(
            version.recorded_at, recorded_from=recorded_from, recorded_to=recorded_to
        ):
            continue
        events.append(
            TimelineEvent(
                id=f"source_version_received:{version.id}",
                event_type="source_version_received",
                title=f"Source version {version.version_number} received",
                subject_key=None,
                recorded_at=version.recorded_at,
                received_at=version.received_at,
                sort_at=version.recorded_at,
                related_entity_id=version.id,
                summary={
                    "content_sha256": version.content_sha256,
                    "media_type": version.media_type,
                    "source_document_id": str(version.source_document_id),
                    "note": "received_at is not valid/effective time",
                },
            )
        )

    # PDF / text extraction
    for extraction in session.scalars(select(SourceExtraction)).all():
        if not _within_recorded_window(
            extraction.created_at, recorded_from=recorded_from, recorded_to=recorded_to
        ):
            continue
        events.append(
            TimelineEvent(
                id=f"pdf_extraction:{extraction.id}",
                event_type="pdf_extraction",
                title=f"Extraction {extraction.extractor_name}@{extraction.extractor_version}",
                subject_key=None,
                recorded_at=extraction.created_at,
                sort_at=extraction.created_at,
                related_entity_id=extraction.id,
                summary={
                    "status": extraction.status,
                    "page_count": extraction.page_count,
                    "source_version_id": str(extraction.source_version_id),
                },
            )
        )

    # Claim assertions
    for assertion in session.scalars(select(ClaimAssertion)).all():
        if not _subject_ok(assertion.subject_key, subject):
            continue
        if not _within_recorded_window(
            assertion.created_at, recorded_from=recorded_from, recorded_to=recorded_to
        ):
            continue
        valid_from, valid_to = _range_bounds(assertion.valid_during)
        events.append(
            TimelineEvent(
                id=f"claim_assertion:{assertion.id}",
                event_type="claim_assertion",
                title=f"Claim asserted: {assertion.predicate}",
                subject_key=assertion.subject_key,
                recorded_at=assertion.created_at,
                valid_from=valid_from,
                valid_to=valid_to,
                sort_at=assertion.created_at,
                related_entity_id=assertion.id,
                summary={
                    "predicate": assertion.predicate,
                    "object_value": assertion.object_value,
                    "assertion_origin": assertion.assertion_origin,
                    "source_version_id": str(assertion.source_version_id),
                },
            )
        )

    # Claim correction / supersession / retraction events
    stmt: Select[tuple[ClaimAssertionEvent, ClaimAssertion]] = select(
        ClaimAssertionEvent, ClaimAssertion
    ).join(ClaimAssertion, ClaimAssertion.id == ClaimAssertionEvent.assertion_id)
    for event, assertion in session.execute(stmt).all():
        if not _subject_ok(assertion.subject_key, subject):
            continue
        if not _within_recorded_window(
            event.recorded_at, recorded_from=recorded_from, recorded_to=recorded_to
        ):
            continue
        # Map lifecycle events; corrections are the primary UI label requested.
        event_type = "claim_correction"
        if event.event_type in {"retracted", "retraction"}:
            event_type = "claim_correction"
        title = f"Claim event ({event.event_type}): {assertion.predicate}"
        events.append(
            TimelineEvent(
                id=f"claim_event:{event.id}",
                event_type=event_type,
                title=title,
                subject_key=assertion.subject_key,
                recorded_at=event.recorded_at,
                sort_at=event.recorded_at,
                related_entity_id=event.id,
                summary={
                    "claim_event_type": event.event_type,
                    "assertion_id": str(assertion.id),
                    "related_assertion_id": (
                        str(event.related_assertion_id) if event.related_assertion_id else None
                    ),
                },
            )
        )

    # Policy versions
    policy_stmt = select(PolicyVersion, PolicyDocument).join(
        PolicyDocument, PolicyDocument.id == PolicyVersion.policy_document_id
    )
    for version, document in session.execute(policy_stmt).all():
        if not _within_recorded_window(
            version.recorded_at, recorded_from=recorded_from, recorded_to=recorded_to
        ):
            continue
        valid_from, valid_to = _range_bounds(version.effective_during)
        events.append(
            TimelineEvent(
                id=f"policy_version:{version.id}",
                event_type="policy_version",
                title=f"Policy {document.policy_key} v{version.version_number}",
                subject_key=None if not subject else None,
                recorded_at=version.recorded_at,
                valid_from=valid_from,
                valid_to=valid_to,
                sort_at=version.recorded_at,
                related_entity_id=version.id,
                summary={
                    "policy_key": document.policy_key,
                    "version_number": version.version_number,
                    "content_sha256": version.content_sha256,
                },
            )
        )
        if subject:
            # Policies are global; keep them when filtering by subject so context remains.
            pass

    # Decisions
    for decision in session.scalars(select(DecisionRecord)).all():
        if not _subject_ok(decision.subject_key, subject):
            continue
        if not _within_recorded_window(
            decision.recorded_at, recorded_from=recorded_from, recorded_to=recorded_to
        ):
            continue
        events.append(
            TimelineEvent(
                id=f"decision_creation:{decision.id}",
                event_type="decision_creation",
                title=f"Decision {decision.decision_key}: {decision.outcome}",
                subject_key=decision.subject_key,
                recorded_at=decision.recorded_at,
                valid_from=decision.valid_at,
                valid_to=None,
                decision_at=decision.decided_at,
                sort_at=decision.recorded_at,
                related_decision_id=decision.id,
                related_entity_id=decision.id,
                summary={
                    "outcome": decision.outcome,
                    "known_at": decision.known_at.isoformat(),
                    "policy_version_id": str(decision.policy_version_id),
                    "decision_type": decision.decision_type,
                },
            )
        )

    # Impact cases
    impact_stmt = select(ImpactCase, DecisionRecord).join(
        DecisionRecord, DecisionRecord.id == ImpactCase.decision_record_id
    )
    for case, decision in session.execute(impact_stmt).all():
        if not _subject_ok(decision.subject_key, subject):
            continue
        if not _within_recorded_window(
            case.created_at, recorded_from=recorded_from, recorded_to=recorded_to
        ):
            continue
        events.append(
            TimelineEvent(
                id=f"impact_case_creation:{case.id}",
                event_type="impact_case_creation",
                title=f"Impact case: {case.classification}",
                subject_key=decision.subject_key,
                recorded_at=case.created_at,
                sort_at=case.created_at,
                related_decision_id=decision.id,
                related_entity_id=case.id,
                summary={
                    "classification": case.classification,
                    "trigger_type": case.trigger_type,
                    "reason_codes": case.reason_codes,
                    "impact_case_id": str(case.id),
                },
            )
        )

    events.sort(key=lambda item: item.sort_at, reverse=True)
    limited = events[:limit]
    return TimelineResponse(
        events=limited,
        total=len(events),
        filters={
            "subject": subject,
            "recorded_from": recorded_from.isoformat() if recorded_from else None,
            "recorded_to": recorded_to.isoformat() if recorded_to else None,
            "limit": limit,
        },
    )
