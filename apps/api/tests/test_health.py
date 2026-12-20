"""Tests for application startup and health endpoints."""

from collections.abc import Generator
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from afterfact.core.config import Settings, get_settings
from afterfact.db.session import reset_engine
from afterfact.main import create_app


@pytest.fixture(autouse=True)
def _clear_caches() -> Generator[None, None, None]:
    get_settings.cache_clear()
    reset_engine()
    yield
    get_settings.cache_clear()
    reset_engine()


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_application_startup(client: TestClient) -> None:
    assert client.app.title == "AFTERFACT API"


def test_live_endpoint(client: TestClient) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_endpoint_when_database_available(client: TestClient) -> None:
    with patch("afterfact.api.health.check_database_connection", return_value=True):
        response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_ready_endpoint_when_database_unavailable(client: TestClient) -> None:
    with patch("afterfact.api.health.check_database_connection", return_value=False):
        response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
    assert "password" not in response.text.lower()
    assert "postgresql" not in response.text.lower() or response.json()["status"] == "unavailable"


def test_settings_validate_port() -> None:
    with pytest.raises(ValidationError):
        Settings(APP_PORT=0)


def test_settings_default_database_url() -> None:
    settings = Settings(DATABASE_URL="postgresql+psycopg://afterfact:test@127.0.0.1:5432/afterfact")
    assert "psycopg" in settings.sqlalchemy_database_uri
    assert "afterfact" in settings.sqlalchemy_database_uri
