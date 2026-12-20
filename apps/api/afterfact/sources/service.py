"""Source registry persistence operations."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from afterfact.db.models import SourceDocument, SourceVersion
from afterfact.sources.schemas import SourceDocumentCreate, SourceVersionCreate
from afterfact.temporal.ranges import ensure_aware_utc


class SourceNotFoundError(LookupError):
    """Raised when a source document does not exist."""


class SourceConflictError(ValueError):
    """Raised when a unique constraint or business conflict occurs."""


def create_source_document(session: Session, payload: SourceDocumentCreate) -> SourceDocument:
    document = SourceDocument(
        id=uuid4(),
        source_type=payload.source_type.value,
        display_name=payload.display_name,
        external_reference=payload.external_reference,
        metadata_=payload.metadata,
    )
    session.add(document)
    session.commit()
    session.refresh(document)
    return document


def add_source_version(
    session: Session,
    source_id: UUID,
    payload: SourceVersionCreate,
) -> SourceVersion:
    document = session.get(SourceDocument, source_id)
    if document is None:
        raise SourceNotFoundError(str(source_id))

    received_at = ensure_aware_utc(payload.received_at)
    issued_at = (
        ensure_aware_utc(payload.source_issued_at) if payload.source_issued_at is not None else None
    )

    version = SourceVersion(
        id=uuid4(),
        source_document_id=source_id,
        version_number=payload.version_number,
        content_sha256=payload.content_sha256,
        media_type=payload.media_type,
        byte_size=payload.byte_size,
        storage_uri=payload.storage_uri,
        source_issued_at=issued_at,
        received_at=received_at,
        recorded_at=datetime.now(UTC),
        metadata_=payload.metadata,
    )
    session.add(version)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise SourceConflictError("source version conflicts with an existing version") from exc
    session.refresh(version)

    document.updated_at = datetime.now(UTC)
    session.add(document)
    session.commit()
    return version


def get_source_with_versions(session: Session, source_id: UUID) -> SourceDocument:
    stmt = (
        select(SourceDocument)
        .where(SourceDocument.id == source_id)
        .options(selectinload(SourceDocument.versions))
    )
    document = session.scalar(stmt)
    if document is None:
        raise SourceNotFoundError(str(source_id))
    document.versions.sort(key=lambda item: item.version_number)
    return document
