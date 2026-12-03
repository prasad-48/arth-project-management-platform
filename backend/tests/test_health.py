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


def test_production_rejects_placeholder_jwt_secret() -> None:
    """Production startup fails if JWT_SECRET_KEY uses the dev placeholder."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production")

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            jwt_secret_key="change_me_another_placeholder_secret_key",
        )


def test_production_rejects_blank_padded_jwt_secret() -> None:
    """Production startup fails if JWT_SECRET_KEY has fewer than 32 non-whitespace chars."""
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            jwt_secret_key="short_secret" + (" " * 25),
        )


def test_production_accepts_valid_jwt_secret() -> None:
    """Production startup succeeds with a strong 32+ character non-placeholder secret."""
    cfg = Settings(
        _env_file=None,
        app_env="production",
        jwt_secret_key="prod_super_secret_key_with_sufficient_entropy_12345",
    )
    assert cfg.app_env == "production"
    assert len(cfg.jwt_secret_key) >= 32


def test_cors_origins_parse_comma_separated_values() -> None:
    """CORS_ORIGINS accepts a comma-separated frontend origin list."""
    cfg = Settings(
        _env_file=None,
        cors_origins="https://app.example.com, https://admin.example.com",
    )
    assert cfg.cors_origins == [
        "https://app.example.com",
        "https://admin.example.com",
    ]


def test_production_rejects_wildcard_cors_origin() -> None:
    """Production rejects wildcard CORS origins."""
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            jwt_secret_key="prod_super_secret_key_with_sufficient_entropy_12345",
            cors_origins="*",
        )


def test_production_accepts_explicit_cors_origins() -> None:
    """Production accepts an explicit frontend origin list."""
    cfg = Settings(
        _env_file=None,
        app_env="production",
        jwt_secret_key="prod_super_secret_key_with_sufficient_entropy_12345",
        cors_origins="https://app.example.com",
    )
    assert cfg.cors_origins == ["https://app.example.com"]
