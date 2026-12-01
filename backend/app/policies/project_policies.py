from collections.abc import Iterable
from typing import Any

from app.policies.exceptions import AuthorizationError


def is_project_member(user: Any, project: Any) -> bool:
    """Return True if the user appears in the project's members collection."""
    user_id = getattr(user, "id", None)
    members = getattr(project, "members", None)
    if user_id is None or members is None or isinstance(members, (str, bytes)):
        return False
    if not isinstance(members, Iterable):
        return False
    return any(getattr(member, "user_id", None) == user_id for member in members)


def is_project_owner(user: Any, project: Any) -> bool:
    """Return True if the user is the project owner."""
    user_id = getattr(user, "id", None)
    owner_id = getattr(project, "owner_id", None)
    return user_id is not None and owner_id is not None and owner_id == user_id


def authorize_project_read(user: Any, project: Any) -> None:
    """Policy 1: Only project members can view the project."""
    if not is_project_member(user, project):
        raise AuthorizationError("Only project members can view this project")


def authorize_project_update(user: Any, project: Any) -> None:
    """Policy 2: Only the project owner can update the project."""
    if not is_project_owner(user, project):
        raise AuthorizationError("Only the project owner can update this project")


def authorize_project_delete(user: Any, project: Any) -> None:
    """Policy 3: Only the project owner can delete the project."""
    if not is_project_owner(user, project):
        raise AuthorizationError("Only the project owner can delete this project")


def authorize_project_manage_members(user: Any, project: Any) -> None:
    """Only the project owner can add or remove project members."""
    if not is_project_owner(user, project):
        raise AuthorizationError("Only the project owner can manage project members")
