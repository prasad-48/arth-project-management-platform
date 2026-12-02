from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.session import get_db
from app.main import app


@pytest.fixture()
def dashboard_client(tmp_path: Path) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    """Provide a TestClient with an isolated Alembic-migrated SQLite database."""
    db_file = tmp_path / "test_dashboard.db"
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


def _register_and_login(
    client: TestClient,
    *,
    name: str,
    email: str,
) -> tuple[int, dict[str, str]]:
    password = "Password123"
    registered = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert registered.status_code == 201

    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200

    return registered.json()["id"], {
        "Authorization": f"Bearer {login.json()['access_token']}"
    }


def _create_project(
    client: TestClient,
    headers: dict[str, str],
    name: str,
) -> int:
    response = client.post(
        "/api/projects",
        headers=headers,
        json={"name": name},
    )
    assert response.status_code == 201
    return response.json()["id"]


def _add_member(
    client: TestClient,
    owner_headers: dict[str, str],
    project_id: int,
    user_id: int,
) -> None:
    response = client.post(
        f"/api/projects/{project_id}/members",
        headers=owner_headers,
        json={"user_id": user_id},
    )
    assert response.status_code == 201


def _create_task(
    client: TestClient,
    headers: dict[str, str],
    project_id: int,
    title: str,
    *,
    description: str = "Description",
) -> dict:
    response = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=headers,
        json={"title": title, "description": description},
    )
    assert response.status_code == 201
    return response.json()


def test_dashboard_counts_visible_projects_and_tasks(
    dashboard_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Dashboard counts visible projects and tasks correctly."""
    client, _ = dashboard_client
    owner_id, owner_headers = _register_and_login(
        client, name="Owner", email="dashboard-owner@example.com"
    )
    member_id, member_headers = _register_and_login(
        client, name="Member", email="dashboard-member@example.com"
    )

    active_project_id = _create_project(client, owner_headers, "Active Project")
    completed_project_id = _create_project(client, owner_headers, "Completed Project")
    empty_project_id = _create_project(client, owner_headers, "Empty Project")

    _add_member(client, owner_headers, active_project_id, member_id)
    _add_member(client, owner_headers, completed_project_id, member_id)

    active_task = _create_task(
        client,
        owner_headers,
        active_project_id,
        "Active task",
    )
    completed_task = _create_task(
        client,
        owner_headers,
        completed_project_id,
        "Completed task",
    )

    completed = client.patch(
        f"/api/tasks/{completed_task['id']}",
        headers=owner_headers,
        json={"assignee_id": member_id, "status": "Completed"},
    )
    assert completed.status_code == 200

    response = client.get("/api/dashboard/stats", headers=member_headers)
    assert response.status_code == 200

    stats = response.json()
    assert stats == {
        "total_projects": 2,
        "active_projects": 1,
        "total_tasks": 2,
        "completed_tasks": 1,
        "pending_tasks": 1,
    }

    member_can_read_active_task = client.get(
        f"/api/tasks/{active_task['id']}",
        headers=member_headers,
    )
    assert member_can_read_active_task.status_code == 200


def test_dashboard_membership_isolation(
    dashboard_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Projects and tasks outside a user's membership are excluded."""
    client, _ = dashboard_client
    _, owner_headers = _register_and_login(
        client, name="Owner", email="isolation-owner@example.com"
    )
    _, outsider_headers = _register_and_login(
        client, name="Outsider", email="isolation-outsider@example.com"
    )

    private_project_id = _create_project(client, owner_headers, "Private Project")
    _create_task(client, owner_headers, private_project_id, "Private task")

    response = client.get("/api/dashboard/stats", headers=outsider_headers)
    assert response.status_code == 200
    assert response.json() == {
        "total_projects": 0,
        "active_projects": 0,
        "total_tasks": 0,
        "completed_tasks": 0,
        "pending_tasks": 0,
    }


def test_dashboard_zero_projects_tasks(
    dashboard_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A registered user with no memberships receives zero dashboard counts."""
    client, _ = dashboard_client
    _, headers = _register_and_login(
        client, name="Empty", email="empty-dashboard@example.com"
    )

    response = client.get("/api/dashboard/stats", headers=headers)
    assert response.status_code == 200
    assert response.json() == {
        "total_projects": 0,
        "active_projects": 0,
        "total_tasks": 0,
        "completed_tasks": 0,
        "pending_tasks": 0,
    }


def test_dashboard_requires_authentication(
    dashboard_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """The dashboard endpoint rejects unauthenticated requests."""
    client, _ = dashboard_client

    response = client.get("/api/dashboard/stats")
    assert response.status_code == 401
