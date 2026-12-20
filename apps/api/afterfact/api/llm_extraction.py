"""HTTP routes for structured LLM extraction runs."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from afterfact.db.session import get_db
from afterfact.llm_extraction import service
from afterfact.llm_extraction.schemas import LlmExtractionResponse, LlmExtractionRunRead

router = APIRouter(tags=["llm-extraction"])


@router.post(
    "/api/v1/source-versions/{version_id}/llm-extraction",
    response_model=LlmExtractionResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_llm_extraction(
    version_id: UUID,
    session: Session = Depends(get_db),
) -> LlmExtractionResponse:
    try:
        return service.run_llm_extraction(session, version_id)
    except service.LlmExtractionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="source version not found"
        ) from exc
    except service.LlmExtractionError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": exc.code, "message": exc.message},
        ) from exc


@router.get(
    "/api/v1/llm-extraction-runs/{run_id}",
    response_model=LlmExtractionRunRead,
)
def get_llm_extraction_run(
    run_id: UUID,
    session: Session = Depends(get_db),
) -> LlmExtractionRunRead:
    try:
        return service.get_llm_run(session, run_id)
    except service.LlmExtractionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="llm extraction run not found"
        ) from exc
