"""HTTP routes for impact analysis and impact cases."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from afterfact.db.session import get_db
from afterfact.decisions.service import SnapshotIntegrityError
from afterfact.impact import service
from afterfact.impact.schemas import (
    ImpactAnalysisRequest,
    ImpactAnalysisResponse,
    ImpactCaseDetail,
    ImpactCaseEventCreate,
)

router = APIRouter(tags=["impact"])


@router.post(
    "/api/v1/impact-analysis",
    response_model=ImpactAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
)
def analyse_impact(
    payload: ImpactAnalysisRequest,
    session: Session = Depends(get_db),
) -> ImpactAnalysisResponse:
    try:
        return service.run_impact_analysis(session, payload)
    except service.ImpactValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except SnapshotIntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"snapshot integrity failure: {exc}",
        ) from exc


@router.get("/api/v1/impact-cases", response_model=list[ImpactCaseDetail])
def list_cases(
    classification: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    decision_id: UUID | None = None,
    trigger_type: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db),
) -> list[ImpactCaseDetail]:
    return service.list_impact_cases(
        session,
        classification=classification,
        status=status_filter,
        decision_id=decision_id,
        trigger_type=trigger_type,
        limit=limit,
        offset=offset,
    )


@router.get("/api/v1/impact-cases/{case_id}", response_model=ImpactCaseDetail)
def get_case(case_id: UUID, session: Session = Depends(get_db)) -> ImpactCaseDetail:
    try:
        return service.get_impact_case(session, case_id)
    except service.ImpactCaseNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="impact case not found"
        ) from exc


@router.post(
    "/api/v1/impact-cases/{case_id}/events",
    response_model=ImpactCaseDetail,
    status_code=status.HTTP_201_CREATED,
)
def add_case_event(
    case_id: UUID,
    payload: ImpactCaseEventCreate,
    session: Session = Depends(get_db),
) -> ImpactCaseDetail:
    try:
        return service.add_impact_case_event(session, case_id, payload)
    except service.ImpactCaseNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="impact case not found"
        ) from exc
    except service.ImpactTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except service.ImpactValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
