from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.session import get_db
from app.main import app
from app.models import Task


@pytest.fixture()
def project_client(tmp_path: Path) -> tuple[TestClient, sessionmaker[Session]]:
    """Provide a TestClient backed by an isolated Alembic-migrated SQLite database."""
    db_file = tmp_path / "test_projects.db"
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
    password: str = "Password123",
) -> tuple[int, dict[str, str]]:
    reg = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg.status_code == 201
    user_id = reg.json()["id"]

    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    token = login.json()["access_token"]
    return user_id, {"Authorization": f"Bearer {token}"}


def test_unauthenticated_project_requests_return_401(
    project_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """All project and membership endpoints require authentication."""
    client, _ = project_client
    assert client.post("/api/projects", json={"name": "P"}).status_code == 401
    assert client.get("/api/projects").status_code == 401
    assert client.get("/api/projects/1").status_code == 401
    assert client.patch("/api/projects/1", json={"name": "P2"}).status_code == 401
    assert client.delete("/api/projects/1").status_code == 401
    assert client.post("/api/projects/1/members", json={"user_id": 2}).status_code == 401
    assert client.delete("/api/projects/1/members/2").status_code == 401


def test_create_project_sets_owner_and_auto_membership_and_lists_member_projects(
    project_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Creating a project sets creator as owner + member; listing returns only member projects."""
    client, _ = project_client
    owner_id, owner_headers = _register_and_login(client, name="Owner", email="owner@example.com")
    _, outsider_headers = _register_and_login(client, name="Outsider", email="out@example.com")

    created = client.post(
        "/api/projects",
        headers=owner_headers,
        json={"name": "ARTH Core", "description": "Main project"},
    )
    assert created.status_code == 201
    project = created.json()
    assert project["owner_id"] == owner_id
    assert project["name"] == "ARTH Core"

    detail = client.get(f"/api/projects/{project['id']}", headers=owner_headers)
    assert detail.status_code == 200
    member_ids = [m["user_id"] for m in detail.json()["members"]]
    assert member_ids == [owner_id]

    owner_list = client.get("/api/projects", headers=owner_headers)
    assert owner_list.status_code == 200
    assert [p["id"] for p in owner_list.json()] == [project["id"]]

    outsider_list = client.get("/api/projects", headers=outsider_headers)
    assert outsider_list.status_code == 200
    assert outsider_list.json() == []


def test_project_visibility_update_and_delete_pbac(
    project_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Members can view; only owner can update/delete; non-members get 403."""
    client, _ = project_client
    _, owner_headers = _register_and_login(client, name="Owner", email="owner@example.com")
    member_id, member_headers = _register_and_login(client, name="Member", email="mem@example.com")
    _, outsider_headers = _register_and_login(client, name="Outsider", email="out@example.com")

    proj_id = client.post(
        "/api/projects",
        headers=owner_headers,
        json={"name": "Alpha"},
    ).json()["id"]

    add_res = client.post(
        f"/api/projects/{proj_id}/members",
        headers=owner_headers,
        json={"user_id": member_id},
    )
    assert add_res.status_code == 201

    assert client.get(f"/api/projects/{proj_id}", headers=member_headers).status_code == 200
    assert client.get(f"/api/projects/{proj_id}", headers=outsider_headers).status_code == 403

    assert (
        client.patch(
            f"/api/projects/{proj_id}",
            headers=member_headers,
            json={"name": "Hacked"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/projects/{proj_id}",
            headers=outsider_headers,
            json={"name": "Hacked"},
        ).status_code
        == 403
    )

    updated = client.patch(
        f"/api/projects/{proj_id}",
        headers=owner_headers,
        json={"name": "Alpha Renamed", "description": "Updated"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Alpha Renamed"

    assert client.delete(f"/api/projects/{proj_id}", headers=member_headers).status_code == 403
    assert client.delete(f"/api/projects/{proj_id}", headers=outsider_headers).status_code == 403
    assert client.delete(f"/api/projects/{proj_id}", headers=owner_headers).status_code == 204
    assert client.get(f"/api/projects/{proj_id}", headers=owner_headers).status_code == 404


def test_member_management_rules_and_conflicts(
    project_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Owner-only membership, duplicate 409, self-removal 409, assigned-task 409, and valid removal."""
    client, session_factory = project_client
    owner_id, owner_headers = _register_and_login(client, name="Owner", email="owner@example.com")
    m1_id, m1_headers = _register_and_login(client, name="Member1", email="m1@example.com")
    m2_id, _ = _register_and_login(client, name="Member2", email="m2@example.com")

    proj_id = client.post(
        "/api/projects",
        headers=owner_headers,
        json={"name": "Team Project"},
    ).json()["id"]

    assert client.post(
        f"/api/projects/{proj_id}/members",
        headers=owner_headers,
        json={"user_id": m1_id},
    ).status_code == 201

    # Non-owner cannot add or remove members
    assert (
        client.post(
            f"/api/projects/{proj_id}/members",
            headers=m1_headers,
            json={"user_id": m2_id},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/projects/{proj_id}/members/{m1_id}",
            headers=m1_headers,
        ).status_code
        == 403
    )

    # Duplicate membership -> 409
    assert (
        client.post(
            f"/api/projects/{proj_id}/members",
            headers=owner_headers,
            json={"user_id": m1_id},
        ).status_code
        == 409
    )

    # Owner self-removal -> 409
    assert (
        client.delete(
            f"/api/projects/{proj_id}/members/{owner_id}",
            headers=owner_headers,
        ).status_code
        == 409
    )

    # Assign a task to m1, then verify removal is blocked with 409
    with session_factory() as db:
        task = Task(
            project_id=proj_id,
            creator_id=owner_id,
            assignee_id=m1_id,
            title="Assigned work",
            description="Must be reassigned before removal",
        )
        db.add(task)
        db.commit()
        task_id = task.id

    assert (
        client.delete(
            f"/api/projects/{proj_id}/members/{m1_id}",
            headers=owner_headers,
        ).status_code
        == 409
    )

    # Reassign task to owner, then removal succeeds
    with session_factory() as db:
        db_task = db.get(Task, task_id)
        assert db_task is not None
        assert db_task.assignee_id == m1_id
        db_task.assignee_id = owner_id
        db.commit()

    assert (
        client.delete(
            f"/api/projects/{proj_id}/members/{m1_id}",
            headers=owner_headers,
        ).status_code
        == 204
    )
    assert client.get(f"/api/projects/{proj_id}", headers=m1_headers).status_code == 403


def test_missing_project_or_user_returns_404(
    project_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Missing project or target user returns 404 Not Found."""
    client, _ = project_client
    _, owner_headers = _register_and_login(client, name="Owner", email="owner@example.com")

    assert client.get("/api/projects/9999", headers=owner_headers).status_code == 404
    assert (
        client.patch(
            "/api/projects/9999",
            headers=owner_headers,
            json={"name": "Nope"},
        ).status_code
        == 404
    )
    assert client.delete("/api/projects/9999", headers=owner_headers).status_code == 404

    proj_id = client.post(
        "/api/projects",
        headers=owner_headers,
        json={"name": "Real"},
    ).json()["id"]

    assert (
        client.post(
            f"/api/projects/{proj_id}/members",
            headers=owner_headers,
            json={"user_id": 9999},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/projects/{proj_id}/members/9999",
            headers=owner_headers,
        ).status_code
        == 404
    )


def test_patch_project_rejects_explicit_null_name_and_allows_omitted_name(
    project_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """PATCH /api/projects/{id} rejects {"name": null} with 422 while allowing omitted name."""
    client, _ = project_client
    _, owner_headers = _register_and_login(client, name="Owner", email="owner@example.com")

    proj_id = client.post(
        "/api/projects",
        headers=owner_headers,
        json={"name": "Original Name", "description": "Initial"},
    ).json()["id"]

    null_res = client.patch(
        f"/api/projects/{proj_id}",
        headers=owner_headers,
        json={"name": None},
    )
    assert null_res.status_code == 422

    desc_only = client.patch(
        f"/api/projects/{proj_id}",
        headers=owner_headers,
        json={"description": "Updated description only"},
    )
    assert desc_only.status_code == 200
    assert desc_only.json()["name"] == "Original Name"
    assert desc_only.json()["description"] == "Updated description only"
