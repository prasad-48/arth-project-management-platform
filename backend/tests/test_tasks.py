from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.session import get_db
from app.main import app
from app.models import Task, User
from app.policies import AuthorizationError
from app.schemas.task import TaskCreateRequest
from app.services.task_service import create_task, list_project_tasks


@pytest.fixture()
def task_client(tmp_path: Path) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    """Provide a TestClient backed by an isolated Alembic-migrated SQLite database."""
    db_file = tmp_path / "test_tasks.db"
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

    logged_in = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert logged_in.status_code == 200
    headers = {"Authorization": f"Bearer {logged_in.json()['access_token']}"}
    return registered.json()["id"], headers


def _create_project(
    client: TestClient,
    headers: dict[str, str],
    name: str,
) -> int:
    created = client.post(
        "/api/projects",
        headers=headers,
        json={"name": name},
    )
    assert created.status_code == 201
    return created.json()["id"]


def _add_member(
    client: TestClient,
    owner_headers: dict[str, str],
    project_id: int,
    member_id: int,
) -> None:
    added = client.post(
        f"/api/projects/{project_id}/members",
        headers=owner_headers,
        json={"user_id": member_id},
    )
    assert added.status_code == 201


def test_member_creates_task_with_authenticated_user_as_creator(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = task_client
    member_id, member_headers = _register_and_login(
        client,
        name="Member",
        email="member@example.com",
    )
    owner_id, owner_headers = _register_and_login(
        client,
        name="Owner",
        email="owner@example.com",
    )
    project_id = _create_project(client, owner_headers, "ARTH Core")
    _add_member(client, owner_headers, project_id, member_id)

    with session_factory() as db:
        member = db.get(User, member_id)
        assert member is not None
        task = create_task(
            db,
            member,
            project_id,
            TaskCreateRequest(title="Implement task service"),
        )
        assert task.creator_id == member_id
        assert task.creator_id != owner_id


def test_created_task_defaults_to_todo_and_medium_priority(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = task_client
    owner_id, owner_headers = _register_and_login(
        client,
        name="Owner",
        email="owner@example.com",
    )
    project_id = _create_project(client, owner_headers, "Defaults")

    with session_factory() as db:
        owner = db.get(User, owner_id)
        assert owner is not None
        task = create_task(
            db,
            owner,
            project_id,
            TaskCreateRequest(title="Defaulted task"),
        )
        assert task.status == "Todo"
        assert task.priority == "Medium"


def test_valid_project_member_assignee_is_accepted(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = task_client
    owner_id, owner_headers = _register_and_login(
        client,
        name="Owner",
        email="owner@example.com",
    )
    assignee_id, _ = _register_and_login(
        client,
        name="Assignee",
        email="assignee@example.com",
    )
    project_id = _create_project(client, owner_headers, "Assigned Work")
    _add_member(client, owner_headers, project_id, assignee_id)

    with session_factory() as db:
        owner = db.get(User, owner_id)
        assert owner is not None
        task = create_task(
            db,
            owner,
            project_id,
            TaskCreateRequest(title="Assigned task", assignee_id=assignee_id),
        )
        assert task.assignee_id == assignee_id


def test_non_member_task_creation_is_denied(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = task_client
    owner_id, owner_headers = _register_and_login(
        client,
        name="Owner",
        email="owner@example.com",
    )
    outsider_id, _ = _register_and_login(
        client,
        name="Outsider",
        email="outsider@example.com",
    )
    project_id = _create_project(client, owner_headers, "Private")

    with session_factory() as db:
        outsider = db.get(User, outsider_id)
        assert outsider is not None
        with pytest.raises(AuthorizationError) as exc:
            create_task(
                db,
                outsider,
                project_id,
                TaskCreateRequest(title="Forbidden task"),
            )
        assert exc.value.status_code == 403


def test_missing_project_returns_404(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = task_client
    user_id, _ = _register_and_login(
        client,
        name="User",
        email="user@example.com",
    )

    with session_factory() as db:
        user = db.get(User, user_id)
        assert user is not None
        with pytest.raises(HTTPException) as exc:
            create_task(
                db,
                user,
                999999,
                TaskCreateRequest(title="Missing project"),
            )
        assert exc.value.status_code == 404


def test_missing_assignee_returns_404(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = task_client
    owner_id, owner_headers = _register_and_login(
        client,
        name="Owner",
        email="owner@example.com",
    )
    project_id = _create_project(client, owner_headers, "Missing Assignee")

    with session_factory() as db:
        owner = db.get(User, owner_id)
        assert owner is not None
        with pytest.raises(HTTPException) as exc:
            create_task(
                db,
                owner,
                project_id,
                TaskCreateRequest(title="Task", assignee_id=999999),
            )
        assert exc.value.status_code == 404


def test_non_project_assignee_returns_409(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = task_client
    owner_id, owner_headers = _register_and_login(
        client,
        name="Owner",
        email="owner@example.com",
    )
    non_member_id, _ = _register_and_login(
        client,
        name="NonMember",
        email="nonmember@example.com",
    )
    project_id = _create_project(client, owner_headers, "Strict Membership")

    with session_factory() as db:
        owner = db.get(User, owner_id)
        assert owner is not None
        with pytest.raises(HTTPException) as exc:
            create_task(
                db,
                owner,
                project_id,
                TaskCreateRequest(title="Task", assignee_id=non_member_id),
            )
        assert exc.value.status_code == 409


def test_member_lists_only_tasks_for_requested_project(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = task_client
    owner_id, owner_headers = _register_and_login(
        client,
        name="Owner",
        email="owner@example.com",
    )
    project_a_id = _create_project(client, owner_headers, "Project A")
    project_b_id = _create_project(client, owner_headers, "Project B")

    with session_factory() as db:
        owner = db.get(User, owner_id)
        assert owner is not None
        create_task(
            db,
            owner,
            project_a_id,
            TaskCreateRequest(title="A newest"),
        )
        create_task(
            db,
            owner,
            project_a_id,
            TaskCreateRequest(title="A older"),
        )
        create_task(
            db,
            owner,
            project_b_id,
            TaskCreateRequest(title="B task"),
        )

        project_a_result = list_project_tasks(db, owner, project_a_id)
        project_a_tasks = project_a_result["items"]
        assert project_a_result["total"] == 2
        assert project_a_result["page"] == 1
        assert project_a_result["page_size"] == 10
        assert project_a_result["total_pages"] == 1
        assert [task.project_id for task in project_a_tasks] == [project_a_id] * 2
        assert {task.title for task in project_a_tasks} == {"A newest", "A older"}


def test_non_member_listing_is_denied(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = task_client
    owner_id, owner_headers = _register_and_login(
        client,
        name="Owner",
        email="owner@example.com",
    )
    outsider_id, _ = _register_and_login(
        client,
        name="Outsider",
        email="outsider@example.com",
    )
    project_id = _create_project(client, owner_headers, "Private Listing")

    with session_factory() as db:
        owner = db.get(User, owner_id)
        outsider = db.get(User, outsider_id)
        assert owner is not None
        assert outsider is not None
        create_task(db, owner, project_id, TaskCreateRequest(title="Visible task"))

        with pytest.raises(AuthorizationError) as exc:
            list_project_tasks(db, outsider, project_id)
        assert exc.value.status_code == 403


def test_task_create_and_list_api_success(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Project members can create and list tasks through the task API."""
    client, _ = task_client
    member_id, member_headers = _register_and_login(
        client,
        name="Member",
        email="api-member@example.com",
    )
    _, owner_headers = _register_and_login(
        client,
        name="Owner",
        email="api-owner@example.com",
    )

    project_id = _create_project(client, owner_headers, "API Project")
    _add_member(client, owner_headers, project_id, member_id)

    created = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=member_headers,
        json={
            "title": "API-created task",
            "description": "Created through the HTTP API",
            "priority": "High",
        },
    )
    assert created.status_code == 201
    data = created.json()
    assert data["project_id"] == project_id
    assert data["creator_id"] == member_id
    assert data["status"] == "Todo"
    assert data["priority"] == "High"

    listed = client.get(
        f"/api/projects/{project_id}/tasks",
        headers=member_headers,
    )
    assert listed.status_code == 200
    listed_data = listed.json()
    assert listed_data["total"] == 1
    assert listed_data["page"] == 1
    assert listed_data["page_size"] == 10
    assert listed_data["total_pages"] == 1
    assert [task["id"] for task in listed_data["items"]] == [data["id"]]


def test_task_create_api_validation_errors_return_422(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Blank titles and invalid assignee IDs fail request validation."""
    client, _ = task_client
    _, owner_headers = _register_and_login(
        client,
        name="Owner",
        email="api-validation-owner@example.com",
    )
    project_id = _create_project(client, owner_headers, "Validation Project")

    blank_title = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        json={"title": "   "},
    )
    assert blank_title.status_code == 422

    invalid_assignee = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        json={"title": "Invalid assignee", "assignee_id": 0},
    )
    assert invalid_assignee.status_code == 422


def test_task_api_requires_authentication(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Create and list task endpoints reject unauthenticated requests."""
    client, _ = task_client
    _, owner_headers = _register_and_login(
        client,
        name="Owner",
        email="api-auth-owner@example.com",
    )
    project_id = _create_project(client, owner_headers, "Authentication Project")

    assert client.post(
        f"/api/projects/{project_id}/tasks",
        json={"title": "Unauthenticated"},
    ).status_code == 401
    assert client.get(
        f"/api/projects/{project_id}/tasks",
    ).status_code == 401


def test_task_api_denies_non_member_create_and_list(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Centralized PBAC denies non-members for task creation and listing."""
    client, _ = task_client
    _, owner_headers = _register_and_login(
        client,
        name="Owner",
        email="api-pbac-owner@example.com",
    )
    _, outsider_headers = _register_and_login(
        client,
        name="Outsider",
        email="api-pbac-outsider@example.com",
    )
    project_id = _create_project(client, owner_headers, "PBAC Project")

    assert client.post(
        f"/api/projects/{project_id}/tasks",
        headers=outsider_headers,
        json={"title": "Forbidden API task"},
    ).status_code == 403
    assert client.get(
        f"/api/projects/{project_id}/tasks",
        headers=outsider_headers,
    ).status_code == 403


def test_task_update_api_creator_and_assignee_allowed_others_denied(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Creator and assignee can update; outsiders and missing tasks are denied/not found."""
    client, _ = task_client
    _, owner_headers = _register_and_login(
        client, name="Owner", email="update-owner@example.com"
    )
    assignee_id, assignee_headers = _register_and_login(
        client, name="Assignee", email="update-assignee@example.com"
    )
    _, outsider_headers = _register_and_login(
        client, name="Outsider", email="update-outsider@example.com"
    )
    project_id = _create_project(client, owner_headers, "Update Project")
    _add_member(client, owner_headers, project_id, assignee_id)

    created = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        json={
            "title": "Original title",
            "description": "Original description",
            "assignee_id": assignee_id,
        },
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    creator_update = client.patch(
        f"/api/tasks/{task_id}",
        headers=owner_headers,
        json={"priority": "High"},
    )
    assert creator_update.status_code == 200
    assert creator_update.json()["priority"] == "High"

    assignee_update = client.patch(
        f"/api/tasks/{task_id}",
        headers=assignee_headers,
        json={"title": "Assignee updated title", "description": "Updated description"},
    )
    assert assignee_update.status_code == 200
    assert assignee_update.json()["title"] == "Assignee updated title"

    assert client.patch(
        f"/api/tasks/{task_id}",
        headers=outsider_headers,
        json={"title": "Forbidden"},
    ).status_code == 403
    assert client.patch(
        "/api/tasks/999999",
        headers=owner_headers,
        json={"title": "Missing"},
    ).status_code == 404


def test_task_update_assignee_validation(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Task reassignment accepts project members and rejects missing/non-member users."""
    client, _ = task_client
    _, owner_headers = _register_and_login(
        client, name="Owner", email="reassign-owner@example.com"
    )
    member_id, _ = _register_and_login(
        client, name="Member", email="reassign-member@example.com"
    )
    outsider_id, _ = _register_and_login(
        client, name="Outsider", email="reassign-outsider@example.com"
    )
    project_id = _create_project(client, owner_headers, "Reassignment Project")
    _add_member(client, owner_headers, project_id, member_id)

    created = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        json={"title": "Reassignment task"},
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    valid = client.patch(
        f"/api/tasks/{task_id}",
        headers=owner_headers,
        json={"assignee_id": member_id},
    )
    assert valid.status_code == 200
    assert valid.json()["assignee_id"] == member_id

    assert client.patch(
        f"/api/tasks/{task_id}",
        headers=owner_headers,
        json={"assignee_id": outsider_id},
    ).status_code == 409
    assert client.patch(
        f"/api/tasks/{task_id}",
        headers=owner_headers,
        json={"assignee_id": 999999},
    ).status_code == 404


def test_task_completion_api_positive_and_negative_pbac(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Completion succeeds for creator/assignee when complete; incomplete or unauthorized requests are denied."""
    client, _ = task_client
    _, owner_headers = _register_and_login(
        client, name="Owner", email="complete-owner@example.com"
    )
    assignee_id, assignee_headers = _register_and_login(
        client, name="Assignee", email="complete-assignee@example.com"
    )
    _, outsider_headers = _register_and_login(
        client, name="Outsider", email="complete-outsider@example.com"
    )
    project_id = _create_project(client, owner_headers, "Completion Project")
    _add_member(client, owner_headers, project_id, assignee_id)

    complete = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        json={
            "title": "Complete me",
            "description": "Required description",
            "assignee_id": assignee_id,
        },
    )
    assert complete.status_code == 201
    task_id = complete.json()["id"]

    completed = client.patch(
        f"/api/tasks/{task_id}",
        headers=assignee_headers,
        json={"status": "Completed"},
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "Completed"

    no_assignee = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        json={"title": "No assignee", "description": "Present"},
    )
    assert no_assignee.status_code == 201
    assert client.patch(
        f"/api/tasks/{no_assignee.json()['id']}",
        headers=owner_headers,
        json={"status": "Completed"},
    ).status_code == 403

    incomplete = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        json={"title": "Blank description", "description": "   ", "assignee_id": assignee_id},
    )
    assert incomplete.status_code == 201
    assert client.patch(
        f"/api/tasks/{incomplete.json()['id']}",
        headers=assignee_headers,
        json={"status": "Completed"},
    ).status_code == 403

    assert client.patch(
        f"/api/tasks/{task_id}",
        headers=outsider_headers,
        json={"status": "In Progress"},
    ).status_code == 403


def test_task_completion_api_denial_preserves_status(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Non-members and incomplete tasks cannot complete; denied requests preserve Todo status."""
    client, session_factory = task_client
    _, owner_headers = _register_and_login(
        client, name="Owner", email="completion-state-owner@example.com"
    )
    assignee_id, assignee_headers = _register_and_login(
        client, name="Assignee", email="completion-state-assignee@example.com"
    )
    _, outsider_headers = _register_and_login(
        client, name="Outsider", email="completion-state-outsider@example.com"
    )
    project_id = _create_project(client, owner_headers, "Completion State Project")
    _add_member(client, owner_headers, project_id, assignee_id)

    valid = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        json={
            "title": "Valid complete task",
            "description": "Valid description",
            "assignee_id": assignee_id,
        },
    )
    assert valid.status_code == 201
    valid_task_id = valid.json()["id"]

    outsider_denied = client.patch(
        f"/api/tasks/{valid_task_id}",
        headers=outsider_headers,
        json={"status": "Completed"},
    )
    assert outsider_denied.status_code == 403

    outsider_detail = client.get(
        f"/api/tasks/{valid_task_id}",
        headers=owner_headers,
    )
    assert outsider_detail.status_code == 200
    assert outsider_detail.json()["status"] == "Todo"

    with session_factory() as db:
        task = db.get(__import__("app.models", fromlist=["Task"]).Task, valid_task_id)
        assert task is not None
        task.description = None
        db.commit()

    missing_description = client.patch(
        f"/api/tasks/{valid_task_id}",
        headers=assignee_headers,
        json={"status": "Completed"},
    )
    assert missing_description.status_code == 403

    missing_description_detail = client.get(
        f"/api/tasks/{valid_task_id}",
        headers=owner_headers,
    )
    assert missing_description_detail.status_code == 200
    assert missing_description_detail.json()["status"] == "Todo"

    with session_factory() as db:
        task = db.get(__import__("app.models", fromlist=["Task"]).Task, valid_task_id)
        assert task is not None
        task.title = ""
        db.commit()

    missing_title = client.patch(
        f"/api/tasks/{valid_task_id}",
        headers=assignee_headers,
        json={"status": "Completed"},
    )
    assert missing_title.status_code == 403

    missing_title_detail = client.get(
        f"/api/tasks/{valid_task_id}",
        headers=owner_headers,
    )
    assert missing_title_detail.status_code == 200
    assert missing_title_detail.json()["status"] == "Todo"

    with session_factory() as db:
        task = db.get(__import__("app.models", fromlist=["Task"]).Task, valid_task_id)
        assert task is not None
        task.title = "Valid complete task"
        task.description = "Valid description"
        db.commit()

    creator_completed = client.patch(
        f"/api/tasks/{valid_task_id}",
        headers=owner_headers,
        json={"status": "Completed"},
    )
    assert creator_completed.status_code == 200
    assert creator_completed.json()["status"] == "Completed"

    assigned_task = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        json={
            "title": "Assignee completion",
            "description": "Valid description",
            "assignee_id": assignee_id,
        },
    )
    assert assigned_task.status_code == 201

    assignee_completed = client.patch(
        f"/api/tasks/{assigned_task.json()['id']}",
        headers=assignee_headers,
        json={"status": "Completed"},
    )
    assert assignee_completed.status_code == 200
    assert assignee_completed.json()["status"] == "Completed"


def test_task_delete_api_owner_todo_only(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Only the project owner can delete Todo tasks; PBAC denies other users and states."""
    client, _ = task_client
    _, owner_headers = _register_and_login(
        client, name="Owner", email="delete-owner@example.com"
    )
    assignee_id, assignee_headers = _register_and_login(
        client, name="Assignee", email="delete-assignee@example.com"
    )
    project_id = _create_project(client, owner_headers, "Delete Project")
    _add_member(client, owner_headers, project_id, assignee_id)

    todo = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        json={"title": "Delete me", "assignee_id": assignee_id},
    )
    assert todo.status_code == 201
    todo_id = todo.json()["id"]

    assert client.delete(
        f"/api/tasks/{todo_id}",
        headers=assignee_headers,
    ).status_code == 403

    assert client.delete(
        f"/api/tasks/{todo_id}",
        headers=owner_headers,
    ).status_code == 204
    assert client.delete(
        f"/api/tasks/999999",
        headers=owner_headers,
    ).status_code == 404

    non_todo = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        json={
            "title": "Not deletable",
            "description": "Present",
            "assignee_id": assignee_id,
        },
    )
    assert non_todo.status_code == 201
    non_todo_id = non_todo.json()["id"]

    changed = client.patch(
        f"/api/tasks/{non_todo_id}",
        headers=assignee_headers,
        json={"status": "In Progress"},
    )
    assert changed.status_code == 200

    assert client.delete(
        f"/api/tasks/{non_todo_id}",
        headers=owner_headers,
    ).status_code == 403


def test_task_update_and_delete_api_require_authentication(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Standalone task update and delete endpoints require authentication."""
    client, _ = task_client

    assert client.patch(
        "/api/tasks/1",
        json={"title": "Unauthenticated"},
    ).status_code == 401
    assert client.delete("/api/tasks/1").status_code == 401


def test_task_filtering_api(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Search, status, priority, and combined filters return only matching tasks."""
    client, _ = task_client
    _, owner_headers = _register_and_login(
        client, name="Owner", email="filter-owner@example.com"
    )
    project_id = _create_project(client, owner_headers, "Filter Project")

    first = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        json={"title": "Alpha search", "description": "Database migration", "priority": "High"},
    )
    second = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        json={"title": "Beta task", "description": "Frontend work", "priority": "Low"},
    )
    assert first.status_code == 201
    assert second.status_code == 201

    in_progress = client.patch(
        f"/api/tasks/{first.json()['id']}",
        headers=owner_headers,
        json={"status": "In Progress"},
    )
    assert in_progress.status_code == 200

    search = client.get(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        params={"search": "migration"},
    )
    assert search.status_code == 200
    assert search.json()["total"] == 1
    assert search.json()["items"][0]["title"] == "Alpha search"

    status_filter = client.get(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        params={"status": "In Progress"},
    )
    assert status_filter.status_code == 200
    assert status_filter.json()["total"] == 1

    priority_filter = client.get(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        params={"priority": "Low"},
    )
    assert priority_filter.status_code == 200
    assert priority_filter.json()["total"] == 1
    assert priority_filter.json()["items"][0]["title"] == "Beta task"

    combined = client.get(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        params={"search": "Alpha", "status": "In Progress", "priority": "High"},
    )
    assert combined.status_code == 200
    assert combined.json()["total"] == 1


def test_task_pagination_api_empty_results_and_validation(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Pagination metadata is correct, empty searches are handled, and invalid queries return 422."""
    client, _ = task_client
    _, owner_headers = _register_and_login(
        client, name="Owner", email="pagination-owner@example.com"
    )
    project_id = _create_project(client, owner_headers, "Pagination Project")

    for index in range(3):
        created = client.post(
            f"/api/projects/{project_id}/tasks",
            headers=owner_headers,
            json={"title": f"Task {index + 1}"},
        )
        assert created.status_code == 201

    page_one = client.get(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        params={"page": 1, "page_size": 2},
    )
    assert page_one.status_code == 200
    assert page_one.json()["total"] == 3
    assert page_one.json()["page"] == 1
    assert page_one.json()["page_size"] == 2
    assert page_one.json()["total_pages"] == 2
    assert len(page_one.json()["items"]) == 2

    page_two = client.get(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        params={"page": 2, "page_size": 2},
    )
    assert page_two.status_code == 200
    assert len(page_two.json()["items"]) == 1

    empty = client.get(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        params={"search": "does-not-exist"},
    )
    assert empty.status_code == 200
    assert empty.json()["items"] == []
    assert empty.json()["total"] == 0
    assert empty.json()["total_pages"] == 0

    assert client.get(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        params={"page": 0},
    ).status_code == 422
    assert client.get(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        params={"page_size": 101},
    ).status_code == 422
    assert client.get(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        params={"status": "Invalid"},
    ).status_code == 422
    assert client.get(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        params={"priority": "Invalid"},
    ).status_code == 422


def test_task_filtering_api_requires_member_and_authentication(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Filtered task listing requires authentication and project membership."""
    client, _ = task_client
    _, owner_headers = _register_and_login(
        client, name="Owner", email="filter-auth-owner@example.com"
    )
    _, outsider_headers = _register_and_login(
        client, name="Outsider", email="filter-auth-outsider@example.com"
    )
    project_id = _create_project(client, owner_headers, "Filter Security")

    assert client.get(
        f"/api/projects/{project_id}/tasks",
        params={"search": "task"},
    ).status_code == 401
    assert client.get(
        f"/api/projects/{project_id}/tasks",
        headers=outsider_headers,
        params={"status": "Todo"},
    ).status_code == 403


def test_task_detail_api_member_success_and_outsider_denied(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Project members can retrieve complete task details; outsiders receive 403."""
    client, _ = task_client
    _, owner_headers = _register_and_login(
        client, name="Owner", email="detail-owner@example.com"
    )
    member_id, member_headers = _register_and_login(
        client, name="Member", email="detail-member@example.com"
    )
    _, outsider_headers = _register_and_login(
        client, name="Outsider", email="detail-outsider@example.com"
    )
    project_id = _create_project(client, owner_headers, "Detail Project")
    _add_member(client, owner_headers, project_id, member_id)

    created = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        json={
            "title": "Detailed task",
            "description": "Complete task response",
            "assignee_id": member_id,
            "priority": "High",
        },
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    member_detail = client.get(
        f"/api/tasks/{task_id}",
        headers=member_headers,
    )
    assert member_detail.status_code == 200
    detail = member_detail.json()
    assert detail["id"] == task_id
    assert detail["project_id"] == project_id
    assert detail["creator_id"] != member_id
    assert detail["assignee_id"] == member_id
    assert detail["title"] == "Detailed task"
    assert detail["description"] == "Complete task response"
    assert detail["status"] == "Todo"
    assert detail["priority"] == "High"
    assert detail["due_date"] is None
    assert detail["created_at"]
    assert detail["updated_at"]

    outsider_detail = client.get(
        f"/api/tasks/{task_id}",
        headers=outsider_headers,
    )
    assert outsider_detail.status_code == 403


def test_task_detail_api_nonexistent_returns_404(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A nonexistent task returns 404."""
    client, _ = task_client
    _, owner_headers = _register_and_login(
        client, name="Owner", email="detail-missing-owner@example.com"
    )

    missing = client.get(
        "/api/tasks/999999",
        headers=owner_headers,
    )
    assert missing.status_code == 404


def test_task_due_date_create_update_clear_and_api_response(
    task_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Create, update, clear, and return task due dates through the API."""
    client, _ = task_client
    _, owner_headers = _register_and_login(
        client, name="Owner", email="due-date-owner@example.com"
    )
    project_id = _create_project(client, owner_headers, "Due Date Project")

    created = client.post(
        f"/api/projects/{project_id}/tasks",
        headers=owner_headers,
        json={"title": "Due date task", "due_date": "2026-12-31T10:30:00Z"},
    )
    assert created.status_code == 201
    created_data = created.json()
    task_id = created_data["id"]
    assert created_data["due_date"] is not None
    assert created_data["due_date"].startswith("2026-12-31T10:30:00")

    detail = client.get(f"/api/tasks/{task_id}", headers=owner_headers)
    assert detail.status_code == 200
    assert detail.json()["due_date"] is not None
    assert detail.json()["due_date"].startswith("2026-12-31T10:30:00")

    updated = client.patch(
        f"/api/tasks/{task_id}",
        headers=owner_headers,
        json={"due_date": "2027-01-15T15:45:00+00:00"},
    )
    assert updated.status_code == 200
    assert updated.json()["due_date"] is not None
    assert updated.json()["due_date"].startswith("2027-01-15T15:45:00")

    cleared = client.patch(
        f"/api/tasks/{task_id}",
        headers=owner_headers,
        json={"due_date": None},
    )
    assert cleared.status_code == 200
    assert cleared.status_code == 200
    assert cleared.json()["due_date"] is None
