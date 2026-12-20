"""Liveness and readiness health endpoints."""

from fastapi import APIRouter, Response, status

from afterfact.db.session import check_database_connection

router = APIRouter(tags=["health"])


@router.get("/health/live")
def live() -> dict[str, str]:
    """Process is running; does not check the database."""
    return {"status": "ok"}


@router.get("/health/ready")
def ready(response: Response) -> dict[str, str]:
    """Database connectivity check. Returns 503 when PostgreSQL is unreachable."""
    if check_database_connection():
        return {"status": "ready"}
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "unavailable"}
