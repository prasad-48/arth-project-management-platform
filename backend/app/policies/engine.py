from collections.abc import Callable
from enum import StrEnum
from typing import Any

from app.policies.exceptions import AuthorizationError
from app.policies.project_policies import (
    authorize_project_delete,
    authorize_project_manage_members,
    authorize_project_read,
    authorize_project_update,
)
from app.policies.task_policies import (
    authorize_task_complete,
    authorize_task_create,
    authorize_task_delete,
    authorize_task_update,
)


class PolicyAction(StrEnum):
    """Centralized PBAC action identifiers."""

    PROJECT_READ = "project.read"
    PROJECT_UPDATE = "project.update"
    PROJECT_DELETE = "project.delete"
    PROJECT_MANAGE_MEMBERS = "project.manage_members"
    TASK_CREATE = "task.create"
    TASK_UPDATE = "task.update"
    TASK_DELETE = "task.delete"
    TASK_COMPLETE = "task.complete"


_POLICY_HANDLERS: dict[PolicyAction, Callable[[Any, Any], None]] = {
    PolicyAction.PROJECT_READ: authorize_project_read,
    PolicyAction.PROJECT_UPDATE: authorize_project_update,
    PolicyAction.PROJECT_DELETE: authorize_project_delete,
    PolicyAction.PROJECT_MANAGE_MEMBERS: authorize_project_manage_members,
    PolicyAction.TASK_CREATE: authorize_task_create,
    PolicyAction.TASK_UPDATE: authorize_task_update,
    PolicyAction.TASK_DELETE: authorize_task_delete,
    PolicyAction.TASK_COMPLETE: authorize_task_complete,
}


def authorize(user: Any, action: str | PolicyAction, resource: Any) -> None:
    """Evaluate centralized PBAC policy for (user, action, resource); deny by default."""
    if user is None or getattr(user, "id", None) is None:
        raise AuthorizationError("Authenticated user is required")
    if resource is None:
        raise AuthorizationError("Target resource is required")

    try:
        resolved_action = PolicyAction(action)
    except ValueError as exc:
        raise AuthorizationError(f"Unknown authorization action: {action!r}") from exc

    handler = _POLICY_HANDLERS.get(resolved_action)
    if handler is None:
        raise AuthorizationError(f"No policy handler registered for action: {resolved_action}")

    handler(user, resource)
