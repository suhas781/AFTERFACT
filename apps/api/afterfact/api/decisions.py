"""HTTP routes for decision inspection, reconstruction, and replay."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from afterfact.db.session import get_db
from afterfact.decisions import service
from afterfact.decisions.schemas import (
    DecisionCreateRequest,
    DecisionDetail,
    DecisionSummary,
    ReconstructionResponse,
    ReplayResponse,
)

router = APIRouter(prefix="/api/v1/decisions", tags=["decisions"])


@router.post("", response_model=DecisionDetail, status_code=status.HTTP_201_CREATED)
def create_decision(
    payload: DecisionCreateRequest,
    session: Session = Depends(get_db),
) -> DecisionDetail:
    try:
        return service.create_decision(session, payload)
    except service.DecisionValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("", response_model=list[DecisionSummary])
def list_decisions(session: Session = Depends(get_db)) -> list[DecisionSummary]:
    return service.list_decisions(session)


@router.get("/{decision_id}", response_model=DecisionDetail)
def get_decision(decision_id: UUID, session: Session = Depends(get_db)) -> DecisionDetail:
    try:
        return service.get_decision_detail(session, decision_id)
    except service.DecisionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="decision not found"
        ) from exc


@router.get("/{decision_id}/reconstruction", response_model=ReconstructionResponse)
def reconstruct_decision(
    decision_id: UUID,
    session: Session = Depends(get_db),
) -> ReconstructionResponse:
    try:
        return service.reconstruct_decision(session, decision_id)
    except service.DecisionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="decision not found"
        ) from exc
    except service.SnapshotIntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"snapshot integrity failure: {exc}",
        ) from exc


@router.post("/{decision_id}/replay", response_model=ReplayResponse)
def replay_decision(decision_id: UUID, session: Session = Depends(get_db)) -> ReplayResponse:
    try:
        return service.replay_decision(session, decision_id)
    except service.DecisionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="decision not found"
        ) from exc
    except service.SnapshotIntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"snapshot integrity failure: {exc}",
        ) from exc
