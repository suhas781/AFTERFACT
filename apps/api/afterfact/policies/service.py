"""Policy document and version persistence."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from afterfact.core.canonical import sha256_canonical
from afterfact.db.models import PolicyDocument, PolicyVersion
from afterfact.policies.schemas import PolicyContent, PolicyDocumentCreate, PolicyVersionCreate
from afterfact.temporal.ranges import closed_open_range, ensure_aware_utc


class PolicyNotFoundError(LookupError):
    pass


class PolicyConflictError(ValueError):
    pass


def create_policy_document(session: Session, payload: PolicyDocumentCreate) -> PolicyDocument:
    document = PolicyDocument(
        id=uuid4(),
        policy_key=payload.policy_key,
        title=payload.title,
    )
    session.add(document)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise PolicyConflictError("policy_key already exists") from exc
    session.refresh(document)
    return document


def add_policy_version(
    session: Session,
    policy_id: UUID,
    payload: PolicyVersionCreate,
) -> PolicyVersion:
    document = session.get(PolicyDocument, policy_id)
    if document is None:
        raise PolicyNotFoundError(str(policy_id))

    content = payload.policy_content.model_dump(mode="json")
    PolicyContent.model_validate(content)  # strict re-validation
    digest = sha256_canonical(content)
    version = PolicyVersion(
        id=uuid4(),
        policy_document_id=policy_id,
        version_number=payload.version_number,
        content_sha256=digest,
        policy_content=content,
        effective_during=closed_open_range(
            ensure_aware_utc(payload.effective_from),
            ensure_aware_utc(payload.effective_to) if payload.effective_to else None,
        ),
        recorded_at=datetime.now(UTC),
    )
    session.add(version)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise PolicyConflictError("policy version conflict") from exc
    document.updated_at = datetime.now(UTC)
    session.add(document)
    session.commit()
    session.refresh(version)
    return version


def get_policy_with_versions(session: Session, policy_id: UUID) -> PolicyDocument:
    stmt = (
        select(PolicyDocument)
        .where(PolicyDocument.id == policy_id)
        .options(selectinload(PolicyDocument.versions))
    )
    document = session.scalar(stmt)
    if document is None:
        raise PolicyNotFoundError(str(policy_id))
    document.versions.sort(key=lambda item: item.version_number)
    return document
