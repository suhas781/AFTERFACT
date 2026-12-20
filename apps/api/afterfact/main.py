"""FastAPI application entrypoint."""

from fastapi import FastAPI

from afterfact import __version__
from afterfact.api.decisions import router as decisions_router
from afterfact.api.health import router as health_router
from afterfact.api.impact import router as impact_router
from afterfact.api.ingestion import router as ingestion_router
from afterfact.api.llm_extraction import router as llm_extraction_router
from afterfact.api.policies import router as policies_router
from afterfact.api.sources import router as sources_router


def create_app() -> FastAPI:
    """Build and configure the AFTERFACT API application."""
    app = FastAPI(
        title="AFTERFACT API",
        version=__version__,
        description="Temporal evidence and decision-integrity system (v1.1 foundation).",
    )
    app.include_router(health_router)
    app.include_router(sources_router)
    app.include_router(ingestion_router)
    app.include_router(llm_extraction_router)
    app.include_router(policies_router)
    app.include_router(decisions_router)
    app.include_router(impact_router)
    return app


app = create_app()
