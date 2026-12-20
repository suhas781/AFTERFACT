"""Shared pytest fixtures.

Integration tests use an isolated PostgreSQL database (`afterfact_test`) and never
truncate or drop the primary development database (`afterfact`).
"""

from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session, sessionmaker

from afterfact.core.config import get_settings
from afterfact.db.session import get_db, reset_engine
from afterfact.main import create_app

REPO_ROOT = Path(__file__).resolve().parents[3]


def _default_test_database_url() -> str:
    """Derive afterfact_test URL from DATABASE_URL when AFTERFACT_TEST_DATABASE_URL is unset."""
    explicit = os.environ.get("AFTERFACT_TEST_DATABASE_URL")
    if explicit:
        return explicit
    base = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://afterfact:replace_with_local_password@127.0.0.1:15432/afterfact",
    )
    parsed = urlparse(base)
    return urlunparse(parsed._replace(path="/afterfact_test"))


def _admin_url(test_url: str) -> str:
    parsed = urlparse(test_url)
    return urlunparse(parsed._replace(path="/afterfact"))


def _ensure_test_database(test_url: str) -> None:
    admin_engine = create_engine(_admin_url(test_url), isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = 'afterfact_test'")
            ).scalar()
            if not exists:
                conn.execute(text("CREATE DATABASE afterfact_test"))
    finally:
        admin_engine.dispose()


def _run_migrations(test_url: str) -> None:
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "migrations"))
    # migrations/env.py reads Settings / DATABASE_URL
    os.environ["DATABASE_URL"] = test_url
    get_settings.cache_clear()
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session")
def test_database_url() -> str:
    return _default_test_database_url()


@pytest.fixture(scope="session")
def postgres_available(test_database_url: str) -> bool:
    try:
        _ensure_test_database(test_database_url)
        engine = create_engine(test_database_url)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        engine.dispose()
        _run_migrations(test_database_url)
        return True
    except (OperationalError, ProgrammingError, OSError) as exc:
        pytest.skip(f"PostgreSQL test database unavailable: {exc}")
        return False


@pytest.fixture
def db_engine(postgres_available: bool, test_database_url: str) -> Generator[Engine, None, None]:
    assert postgres_available
    os.environ["DATABASE_URL"] = test_database_url
    get_settings.cache_clear()
    reset_engine()
    engine = create_engine(test_database_url, pool_pre_ping=True)
    yield engine
    engine.dispose()
    reset_engine()
    get_settings.cache_clear()


@pytest.fixture
def db_session(db_engine: Engine) -> Generator[Session, None, None]:
    factory = sessionmaker(bind=db_engine, autoflush=False, autocommit=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()
        # Clean only the isolated test database tables.
        with db_engine.begin() as conn:
            conn.execute(
                text(
                    """
                    TRUNCATE TABLE
                        llm_extraction_runs,
                        extraction_candidate_reviews,
                        extraction_candidates,
                        source_extraction_pages,
                        source_extractions,
                        impact_case_events,
                        impact_cases,
                        decision_evidence,
                        decision_snapshots,
                        decision_records,
                        policy_versions,
                        policy_documents,
                        claim_assertion_events,
                        claim_assertions,
                        source_versions,
                        source_documents
                    RESTART IDENTITY CASCADE
                    """
                )
            )


@pytest.fixture
def source_storage_root(tmp_path_factory: pytest.TempPathFactory) -> Generator[str, None, None]:
    root = tmp_path_factory.mktemp("source_blobs")
    previous = os.environ.get("SOURCE_STORAGE_ROOT")
    os.environ["SOURCE_STORAGE_ROOT"] = str(root)
    get_settings.cache_clear()
    yield str(root)
    if previous is None:
        os.environ.pop("SOURCE_STORAGE_ROOT", None)
    else:
        os.environ["SOURCE_STORAGE_ROOT"] = previous
    get_settings.cache_clear()


@pytest.fixture
def api_client(db_session: Session, source_storage_root: str) -> Generator[TestClient, None, None]:
    _ = source_storage_root
    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
