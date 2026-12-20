"""HTTP routes for policy documents and versions."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from afterfact.db.session import get_db
from afterfact.policies import service
from afterfact.policies.schemas import (
    PolicyDocumentCreate,
    PolicyDocumentRead,
    PolicyVersionCreate,
    PolicyVersionRead,
)

router = APIRouter(prefix="/api/v1/policies", tags=["policies"])


@router.post("", response_model=PolicyDocumentRead, status_code=status.HTTP_201_CREATED)
def register_policy(
    payload: PolicyDocumentCreate,
    session: Session = Depends(get_db),
) -> PolicyDocumentRead:
    try:
        document = service.create_policy_document(session, payload)
    except service.PolicyConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return PolicyDocumentRead.model_validate(document)


@router.post(
    "/{policy_id}/versions",
    response_model=PolicyVersionRead,
    status_code=status.HTTP_201_CREATED,
)
def register_policy_version(
    policy_id: UUID,
    payload: PolicyVersionCreate,
    session: Session = Depends(get_db),
) -> PolicyVersionRead:
    try:
        version = service.add_policy_version(session, policy_id, payload)
    except service.PolicyNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="policy not found"
        ) from exc
    except service.PolicyConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return PolicyVersionRead.model_validate(version)


@router.get("/{policy_id}", response_model=PolicyDocumentRead)
def get_policy(policy_id: UUID, session: Session = Depends(get_db)) -> PolicyDocumentRead:
    try:
        document = service.get_policy_with_versions(session, policy_id)
    except service.PolicyNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="policy not found"
        ) from exc
    return PolicyDocumentRead.model_validate(document)
