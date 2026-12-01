import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import app


def test_health_returns_ok() -> None:
    """GET /health returns HTTP 200 and {'status': 'ok'}."""
    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_debug_defaults_to_false() -> None:
    """DEBUG defaults to False when not explicitly set."""
    cfg = Settings(_env_file=None)
    assert cfg.debug is False


def test_invalid_app_env_fails_validation() -> None:
    """Invalid APP_ENV value raises a Pydantic ValidationError."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="staging")
