from fastapi.testclient import TestClient
from pydantic import SecretStr
import pytest
from sqlalchemy import create_engine

from app.core.config import Settings
from app.main import create_app


def database_settings() -> Settings:
    return Settings(
        repository_mode="database",
        database_url=SecretStr("postgresql+psycopg://user:pass@localhost/portsafe"),
    )


def test_database_mode_requires_a_database_url() -> None:
    settings = Settings(repository_mode="database", database_url=None)

    with pytest.raises(ValueError, match="DATABASE_URL is required"):
        create_app(settings_override=settings)


def test_database_status_reports_unavailable_without_switching_modes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.main.database_is_healthy", lambda _: False)
    engine = create_engine("sqlite://")
    application = create_app(
        settings_override=database_settings(),
        database_engine=engine,
    )

    with TestClient(application) as client:
        health = client.get("/api/v1/health")
        status = client.get("/api/v1/status")

    assert health.json() == {
        "status": "degraded",
        "mode": "simulation",
        "simulated": True,
        "repositoryMode": "database",
        "databaseConnected": False,
    }
    assert status.json() == {
        "status": "degraded",
        "mode": "simulation",
        "dataSource": "postgresql",
        "simulated": True,
        "repositoryMode": "database",
        "databaseConnected": False,
    }


def test_database_query_failure_returns_service_error_not_mock_data() -> None:
    engine = create_engine("sqlite://")
    application = create_app(
        settings_override=database_settings(),
        database_engine=engine,
    )

    with TestClient(application) as client:
        response = client.get("/api/v1/ports")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
