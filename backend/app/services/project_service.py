from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models import Project, ProjectMember, Task, User
from app.policies import PolicyAction, authorize
from app.schemas.project import ProjectCreateRequest, ProjectUpdateRequest


def _get_project_or_404(db: Session, project_id: int) -> Project:
    stmt = (
        select(Project)
        .options(selectinload(Project.members).selectinload(ProjectMember.user))
        .where(Project.id == project_id)
    )
    project = db.scalar(stmt)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )
    return project


def create_project(db: Session, current_user: User, payload: ProjectCreateRequest) -> Project:
    """Create a project and automatically add its creator as owner and member."""
    project = Project(
        name=payload.name,
        description=payload.description,
        owner_id=current_user.id,
    )
    db.add(project)
    db.flush()

    membership = ProjectMember(project_id=project.id, user_id=current_user.id)
    db.add(membership)
    db.commit()
    db.refresh(project)
    return project


def list_user_projects(db: Session, current_user: User) -> list[Project]:
    """Return all projects where the authenticated user is a member."""
    stmt = (
        select(Project)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(ProjectMember.user_id == current_user.id)
        .order_by(Project.created_at.desc(), Project.id.desc())
    )
    return list(db.scalars(stmt).all())


def get_project(db: Session, current_user: User, project_id: int) -> Project:
    """Return project details if the user is a member."""
    project = _get_project_or_404(db, project_id)
    authorize(current_user, PolicyAction.PROJECT_READ, project)
    return project


def update_project(
    db: Session,
    current_user: User,
    project_id: int,
    payload: ProjectUpdateRequest,
) -> Project:
    """Update project fields if the user is the project owner."""
    project = _get_project_or_404(db, project_id)
    authorize(current_user, PolicyAction.PROJECT_UPDATE, project)

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(project, field, value)

    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, current_user: User, project_id: int) -> None:
    """Delete a project if the user is the project owner."""
    project = _get_project_or_404(db, project_id)
    authorize(current_user, PolicyAction.PROJECT_DELETE, project)
    db.delete(project)
    db.commit()


def add_project_member(
    db: Session,
    current_user: User,
    project_id: int,
    user_id: int,
) -> ProjectMember:
    """Add an existing user to a project (owner only, no duplicates)."""
    project = _get_project_or_404(db, project_id)
    authorize(current_user, PolicyAction.PROJECT_MANAGE_MEMBERS, project)

    target_user = db.get(User, user_id)
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    existing = db.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == user_id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User is already a member of this project",
        )

    membership = ProjectMember(project_id=project.id, user_id=user_id)
    db.add(membership)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User is already a member of this project",
        ) from exc

    db.refresh(membership)
    membership.user = target_user
    return membership


def remove_project_member(
    db: Session,
    current_user: User,
    project_id: int,
    target_user_id: int,
) -> None:
    """Remove a project member (owner only; blocks self-removal and assigned-task holders)."""
    project = _get_project_or_404(db, project_id)
    authorize(current_user, PolicyAction.PROJECT_MANAGE_MEMBERS, project)

    if target_user_id == project.owner_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Project owner cannot remove themselves",
        )

    membership = db.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == target_user_id,
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project member not found",
        )

    assigned_task_id = db.scalar(
        select(Task.id)
        .where(Task.project_id == project.id, Task.assignee_id == target_user_id)
        .limit(1)
    )
    if assigned_task_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot remove member with assigned tasks; reassign tasks first",
        )

    db.delete(membership)
    db.commit()
