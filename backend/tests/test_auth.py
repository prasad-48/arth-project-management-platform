from datetime import timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import create_access_token, verify_password
from app.db.session import get_db
from app.main import app
from app.models import User


@pytest.fixture()
def auth_client(tmp_path: Path) -> tuple[TestClient, sessionmaker[Session]]:
    """Provide a TestClient backed by an isolated Alembic-migrated SQLite database."""
    db_file = tmp_path / "test_auth.db"
    db_url = f"sqlite:///{db_file}"

    alembic_cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app), testing_session
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_register_stores_argon2_hash_and_hides_password(
    auth_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """User registration normalizes email, stores Argon2 hash, and never returns password_hash."""
    client, session_factory = auth_client

    response = client.post(
        "/api/auth/register",
        json={
            "name": "  Alice Developer  ",
            "email": "Alice@Example.COM",
            "password": "StrongPassword123",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Alice Developer"
    assert data["email"] == "alice@example.com"
    assert "password_hash" not in data
    assert "password" not in data

    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == "alice@example.com"))
        assert user is not None
        assert user.password_hash.startswith("$argon2")
        assert verify_password("StrongPassword123", user.password_hash) is True


def test_register_duplicate_email_returns_409(
    auth_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Duplicate email (case-insensitive) is rejected with 409 Conflict."""
    client, _ = auth_client
    payload = {"name": "Bob", "email": "bob@example.com", "password": "Password123"}

    first = client.post("/api/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post(
        "/api/auth/register",
        json={"name": "Bob 2", "email": "BOB@example.com", "password": "Password123"},
    )
    assert second.status_code == 409


def test_register_validation_errors_return_422(
    auth_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Blank name or short password is rejected with 422."""
    client, _ = auth_client
    res = client.post(
        "/api/auth/register",
        json={"name": "   ", "email": "bad@example.com", "password": "short"},
    )
    assert res.status_code == 422


def test_login_valid_and_invalid_credentials(
    auth_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Valid login returns JWT; wrong password or unknown email returns 401."""
    client, _ = auth_client
    client.post(
        "/api/auth/register",
        json={"name": "Carol", "email": "carol@example.com", "password": "SecretPassword1"},
    )

    ok = client.post(
        "/api/auth/login",
        json={"email": "CAROL@example.com", "password": "SecretPassword1"},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "carol@example.com"
    assert "password_hash" not in body["user"]

    bad_pw = client.post(
        "/api/auth/login",
        json={"email": "carol@example.com", "password": "WrongPassword"},
    )
    assert bad_pw.status_code == 401

    unknown = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "SecretPassword1"},
    )
    assert unknown.status_code == 401


def test_protected_me_requires_valid_non_expired_token(
    auth_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """/api/auth/me allows valid JWT and rejects missing, malformed, or expired tokens with 401."""
    client, _ = auth_client
    reg = client.post(
        "/api/auth/register",
        json={"name": "Dave", "email": "dave@example.com", "password": "Password123"},
    )
    user_id = reg.json()["id"]

    login_res = client.post(
        "/api/auth/login",
        json={"email": "dave@example.com", "password": "Password123"},
    )
    token = login_res.json()["access_token"]

    me_ok = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_ok.status_code == 200
    assert me_ok.json()["email"] == "dave@example.com"

    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer not.a.jwt"}).status_code == 401

    expired_token, _, _ = create_access_token(subject=user_id, expires_delta=timedelta(seconds=-5))
    assert (
        client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"}).status_code
        == 401
    )


def test_logout_invalidates_token(
    auth_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """POST /api/auth/logout revokes the token so subsequent requests return 401."""
    client, _ = auth_client
    client.post(
        "/api/auth/register",
        json={"name": "Eve", "email": "eve@example.com", "password": "Password123"},
    )
    token = client.post(
        "/api/auth/login",
        json={"email": "eve@example.com", "password": "Password123"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    logout_res = client.post("/api/auth/logout", headers=headers)
    assert logout_res.status_code == 200
    assert logout_res.json() == {"message": "Successfully logged out"}

    assert client.get("/api/auth/me", headers=headers).status_code == 401
    assert client.post("/api/auth/logout", headers=headers).status_code == 401
