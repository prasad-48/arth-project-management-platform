from types import SimpleNamespace

import pytest

from app.models import Project, ProjectMember, Task, TaskStatus, User
from app.policies import AuthorizationError, PolicyAction, authorize


def _make_user(user_id: int, name: str) -> User:
    return User(
        id=user_id,
        name=name,
        email=f"{name.lower()}@example.com",
        password_hash="hashed",
    )


@pytest.fixture()
def actors() -> dict[str, User]:
    return {
        "owner": _make_user(1, "Owner"),
        "member": _make_user(2, "Member"),
        "assignee": _make_user(3, "Assignee"),
        "outsider": _make_user(4, "Outsider"),
    }


@pytest.fixture()
def project(actors: dict[str, User]) -> Project:
    proj = Project(id=10, name="ARTH", description="Platform", owner_id=actors["owner"].id)
    proj.members = [
        ProjectMember(id=101, project_id=10, user_id=actors["owner"].id),
        ProjectMember(id=102, project_id=10, user_id=actors["member"].id),
        ProjectMember(id=103, project_id=10, user_id=actors["assignee"].id),
    ]
    return proj


def _make_task(
    project: Project,
    *,
    creator_id: int,
    assignee_id: int | None,
    status: str = TaskStatus.TODO.value,
    title: str = "Implement PBAC",
    description: str | None = "Centralize all policy checks",
) -> Task:
    task = Task(
        id=100,
        project_id=project.id,
        creator_id=creator_id,
        assignee_id=assignee_id,
        title=title,
        description=description,
        status=status,
    )
    task.project = project
    return task


# --- Policy 1: Project visibility (project.read) ---


def test_project_read_allows_owner_and_member_denies_non_member(
    actors: dict[str, User],
    project: Project,
) -> None:
    authorize(actors["owner"], PolicyAction.PROJECT_READ, project)
    authorize(actors["member"], PolicyAction.PROJECT_READ, project)

    with pytest.raises(AuthorizationError) as exc:
        authorize(actors["outsider"], PolicyAction.PROJECT_READ, project)
    assert exc.value.status_code == 403


# --- Policy 2: Project update (project.update) ---


def test_project_update_allows_only_owner(
    actors: dict[str, User],
    project: Project,
) -> None:
    authorize(actors["owner"], PolicyAction.PROJECT_UPDATE, project)

    for denied_actor in (actors["member"], actors["outsider"]):
        with pytest.raises(AuthorizationError) as exc:
            authorize(denied_actor, PolicyAction.PROJECT_UPDATE, project)
        assert exc.value.status_code == 403


# --- Policy 3: Project delete (project.delete) & member management ---


def test_project_delete_and_member_management_allow_only_owner(
    actors: dict[str, User],
    project: Project,
) -> None:
    authorize(actors["owner"], PolicyAction.PROJECT_DELETE, project)
    authorize(actors["owner"], PolicyAction.PROJECT_MANAGE_MEMBERS, project)

    for action in (PolicyAction.PROJECT_DELETE, PolicyAction.PROJECT_MANAGE_MEMBERS):
        for denied_actor in (actors["member"], actors["outsider"]):
            with pytest.raises(AuthorizationError):
                authorize(denied_actor, action, project)


# --- Policy 4: Task creation (task.create) ---


def test_task_create_allows_member_denies_non_member(
    actors: dict[str, User],
    project: Project,
) -> None:
    authorize(actors["owner"], PolicyAction.TASK_CREATE, project)
    authorize(actors["member"], PolicyAction.TASK_CREATE, project)

    with pytest.raises(AuthorizationError):
        authorize(actors["outsider"], PolicyAction.TASK_CREATE, project)


# --- Policy 5: Task update (task.update) ---


def test_task_update_allows_creator_or_assignee_denies_others(
    actors: dict[str, User],
    project: Project,
) -> None:
    task = _make_task(
        project,
        creator_id=actors["member"].id,
        assignee_id=actors["assignee"].id,
    )

    authorize(actors["member"], PolicyAction.TASK_UPDATE, task)
    authorize(actors["assignee"], PolicyAction.TASK_UPDATE, task)

    for denied_actor in (actors["owner"], actors["outsider"]):
        with pytest.raises(AuthorizationError):
            authorize(denied_actor, PolicyAction.TASK_UPDATE, task)


# --- Policy 6: Task delete (task.delete) ---


def test_task_delete_allows_owner_only_when_todo(
    actors: dict[str, User],
    project: Project,
) -> None:
    todo_task = _make_task(
        project,
        creator_id=actors["member"].id,
        assignee_id=actors["assignee"].id,
        status=TaskStatus.TODO.value,
    )
    authorize(actors["owner"], PolicyAction.TASK_DELETE, todo_task)

    for denied_actor in (actors["member"], actors["assignee"], actors["outsider"]):
        with pytest.raises(AuthorizationError):
            authorize(denied_actor, PolicyAction.TASK_DELETE, todo_task)

    for non_todo_status in (TaskStatus.IN_PROGRESS.value, TaskStatus.COMPLETED.value):
        blocked_task = _make_task(
            project,
            creator_id=actors["member"].id,
            assignee_id=actors["assignee"].id,
            status=non_todo_status,
        )
        with pytest.raises(AuthorizationError):
            authorize(actors["owner"], PolicyAction.TASK_DELETE, blocked_task)


# --- Policy 7: Task completion (task.complete) ---


def test_task_complete_valid_for_creator_and_assignee(
    actors: dict[str, User],
    project: Project,
) -> None:
    task = _make_task(
        project,
        creator_id=actors["member"].id,
        assignee_id=actors["assignee"].id,
        status=TaskStatus.IN_PROGRESS.value,
    )

    authorize(actors["member"], PolicyAction.TASK_COMPLETE, task)
    authorize(actors["assignee"], PolicyAction.TASK_COMPLETE, task)


@pytest.mark.parametrize(
    ("assignee_key", "title", "description", "requester_key"),
    [
        (None, "Valid title", "Valid description", "member"),
        ("assignee", "   ", "Valid description", "member"),
        ("assignee", "Valid title", None, "assignee"),
        ("assignee", "Valid title", "   ", "assignee"),
        ("assignee", "Valid title", "Valid description", "owner"),
        ("assignee", "Valid title", "Valid description", "outsider"),
    ],
)
def test_task_complete_denies_incomplete_or_unauthorized_requests(
    actors: dict[str, User],
    project: Project,
    assignee_key: str | None,
    title: str,
    description: str | None,
    requester_key: str,
) -> None:
    task = _make_task(
        project,
        creator_id=actors["member"].id,
        assignee_id=actors[assignee_key].id if assignee_key else None,
        title=title,
        description=description,
    )

    with pytest.raises(AuthorizationError):
        authorize(actors[requester_key], PolicyAction.TASK_COMPLETE, task)


# --- Safe denial for invalid actions & missing/malformed resources ---


def test_unknown_action_and_invalid_resources_deny_safely(
    actors: dict[str, User],
    project: Project,
) -> None:
    with pytest.raises(AuthorizationError):
        authorize(actors["owner"], "project.admin", project)

    with pytest.raises(AuthorizationError):
        authorize(actors["owner"], "", project)

    with pytest.raises(AuthorizationError):
        authorize(actors["owner"], PolicyAction.PROJECT_READ, None)

    with pytest.raises(AuthorizationError):
        authorize(None, PolicyAction.PROJECT_READ, project)

    unsaved_user = SimpleNamespace(id=None)
    malformed_resource = SimpleNamespace(owner_id=None, members=None)
    with pytest.raises(AuthorizationError):
        authorize(unsaved_user, PolicyAction.PROJECT_UPDATE, malformed_resource)

    with pytest.raises(AuthorizationError):
        authorize(actors["owner"], PolicyAction.TASK_DELETE, SimpleNamespace(status="Todo"))
