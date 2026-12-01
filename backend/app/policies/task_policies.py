from typing import Any

from app.models.task import TaskStatus
from app.policies.exceptions import AuthorizationError
from app.policies.project_policies import is_project_member, is_project_owner


def _is_non_empty_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_creator_or_assignee(user: Any, task: Any) -> bool:
    user_id = getattr(user, "id", None)
    if user_id is None:
        return False
    creator_id = getattr(task, "creator_id", None)
    assignee_id = getattr(task, "assignee_id", None)
    return user_id == creator_id or user_id == assignee_id


def authorize_task_create(user: Any, project: Any) -> None:
    """Policy 4: Only project members can create tasks in the project."""
    if not is_project_member(user, project):
        raise AuthorizationError("Only project members can create tasks in this project")


def authorize_task_update(user: Any, task: Any) -> None:
    """Policy 5: Only the task creator or current assignee can update the task."""
    if not _is_creator_or_assignee(user, task):
        raise AuthorizationError("Only the task creator or current assignee can update this task")


def authorize_task_delete(user: Any, task: Any) -> None:
    """Policy 6: Only the project owner can delete a task, and only when status is Todo."""
    project = getattr(task, "project", None)
    if project is None or not is_project_owner(user, project):
        raise AuthorizationError("Only the project owner can delete this task")
    if getattr(task, "status", None) != TaskStatus.TODO.value:
        raise AuthorizationError("Tasks can only be deleted while status is Todo")


def authorize_task_complete(user: Any, task: Any) -> None:
    """Policy 7: Task completion requires creator/assignee, assignee set, and non-empty title & description."""
    if not _is_creator_or_assignee(user, task):
        raise AuthorizationError(
            "Only the task creator or current assignee can complete this task"
        )
    if getattr(task, "assignee_id", None) is None:
        raise AuthorizationError("Task must have an assignee before it can be completed")
    if not _is_non_empty_text(getattr(task, "title", None)):
        raise AuthorizationError("Task must have a non-empty title before it can be completed")
    if not _is_non_empty_text(getattr(task, "description", None)):
        raise AuthorizationError(
            "Task must have a non-empty description before it can be completed"
        )
