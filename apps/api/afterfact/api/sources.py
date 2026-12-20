"""HTTP routes for the source registry."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from afterfact.db.session import get_db
from afterfact.sources import service
from afterfact.sources.schemas import (
    SourceDocumentCreate,
    SourceDocumentRead,
    SourceVersionCreate,
    SourceVersionRead,
)

router = APIRouter(prefix="/api/v1/sources", tags=["sources"])


@router.post("", response_model=SourceDocumentRead, status_code=status.HTTP_201_CREATED)
def register_source(
    payload: SourceDocumentCreate,
    session: Session = Depends(get_db),
) -> SourceDocumentRead:
    document = service.create_source_document(session, payload)
    return SourceDocumentRead.model_validate(document)


@router.post(
    "/{source_id}/versions",
    response_model=SourceVersionRead,
    status_code=status.HTTP_201_CREATED,
)
def register_source_version(
    source_id: UUID,
    payload: SourceVersionCreate,
    session: Session = Depends(get_db),
) -> SourceVersionRead:
    try:
        version = service.add_source_version(session, source_id, payload)
    except service.SourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="source not found"
        ) from exc
    except service.SourceConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="source version conflict",
        ) from exc
    return SourceVersionRead.model_validate(version)


@router.get("/{source_id}", response_model=SourceDocumentRead)
def get_source(source_id: UUID, session: Session = Depends(get_db)) -> SourceDocumentRead:
    try:
        document = service.get_source_with_versions(session, source_id)
    except service.SourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="source not found"
        ) from exc
    return SourceDocumentRead.model_validate(document)
