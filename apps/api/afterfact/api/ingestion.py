"""HTTP routes for PDF upload, extraction read, and candidate review."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from afterfact.db.session import get_db
from afterfact.ingestion import service
from afterfact.ingestion.schemas import (
    CandidateReviewRequest,
    CandidateReviewResponse,
    SourceVersionExtractionRead,
    UploadResponse,
)

router = APIRouter(tags=["ingestion"])


@router.post(
    "/api/v1/sources/{source_id}/upload",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_source_pdf(
    source_id: UUID,
    file: UploadFile = File(...),
    session: Session = Depends(get_db),
) -> UploadResponse:
    data = await file.read()
    try:
        return service.upload_and_extract(
            session,
            source_id,
            filename=file.filename,
            data=data,
        )
    except service.IngestionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="source not found"
        ) from exc
    except service.IngestionError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
    except service.IngestionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": exc.code, "message": exc.message},
        ) from exc


@router.get(
    "/api/v1/source-versions/{version_id}/extraction",
    response_model=SourceVersionExtractionRead,
)
def get_extraction(
    version_id: UUID,
    session: Session = Depends(get_db),
) -> SourceVersionExtractionRead:
    try:
        return service.get_version_extraction(session, version_id)
    except service.IngestionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="extraction not found"
        ) from exc


@router.post(
    "/api/v1/extraction-candidates/{candidate_id}/review",
    response_model=CandidateReviewResponse,
    status_code=status.HTTP_201_CREATED,
)
def review_extraction_candidate(
    candidate_id: UUID,
    payload: CandidateReviewRequest,
    session: Session = Depends(get_db),
) -> CandidateReviewResponse:
    try:
        return service.review_candidate(session, candidate_id, payload)
    except service.IngestionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="candidate not found"
        ) from exc
    except service.IngestionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
