"""FastAPI application entrypoint."""

from fastapi import FastAPI

from afterfact import __version__
from afterfact.api.health import router as health_router


def create_app() -> FastAPI:
    """Build and configure the AFTERFACT API application."""
    app = FastAPI(
        title="AFTERFACT API",
        version=__version__,
        description="Temporal evidence and decision-integrity system (v1.1 foundation).",
    )
    app.include_router(health_router)
    return app


app = create_app()
