from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import Project, ProjectMember, Task, TaskPriority, TaskStatus, User
from app.policies import PolicyAction, authorize
from app.schemas.task import TaskCreateRequest, TaskUpdateRequest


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


def _get_task_or_404(db: Session, task_id: int) -> Task:
    stmt = (
        select(Task)
        .options(
            selectinload(Task.project).selectinload(Project.members)
        )
        .where(Task.id == task_id)
    )
    task = db.scalar(stmt)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )
    return task


def create_task(
    db: Session,
    current_user: User,
    project_id: int,
    payload: TaskCreateRequest,
) -> Task:
    """Create a task in a project after PBAC and assignee validation."""
    project = _get_project_or_404(db, project_id)
    authorize(current_user, PolicyAction.TASK_CREATE, project)

    assignee_id = payload.assignee_id
    if assignee_id is not None:
        assignee = db.get(User, assignee_id)
        if assignee is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Assignee not found",
            )

        is_project_member = any(
            member.user_id == assignee_id for member in project.members
        )
        if not is_project_member:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Assignee must be a member of the project",
            )

    task = Task(
        project_id=project.id,
        creator_id=current_user.id,
        assignee_id=assignee_id,
        title=payload.title,
        description=payload.description,
        priority=payload.priority.value,
        due_date=payload.due_date,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def list_project_tasks(
    db: Session,
    current_user: User,
    project_id: int,
    search: str | None = None,
    status_filter: str | TaskStatus | None = None,
    priority: str | TaskPriority | None = None,
    page: int = 1,
    page_size: int = 10,
) -> dict:
    """Return filtered, paginated tasks for a project member."""
    if page < 1:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY)
    if page_size < 1 or page_size > 100:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY)

    project = _get_project_or_404(db, project_id)
    authorize(current_user, PolicyAction.PROJECT_READ, project)

    filters = [Task.project_id == project.id]

    if search:
        cleaned_search = search.strip()
        if len(cleaned_search) > 200:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY)
        if cleaned_search:
            pattern = f"%{cleaned_search}%"
            filters.append(or_(Task.title.ilike(pattern), Task.description.ilike(pattern)))

    if status_filter is not None:
        try:
            status_value = TaskStatus(status_filter).value
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY) from exc
        filters.append(Task.status == status_value)

    if priority is not None:
        try:
            priority_value = TaskPriority(priority).value
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY) from exc
        filters.append(Task.priority == priority_value)

    count_stmt = select(func.count()).select_from(Task).where(*filters)
    total = db.scalar(count_stmt) or 0

    items_stmt = (
        select(Task)
        .where(*filters)
        .order_by(Task.created_at.desc(), Task.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = list(db.scalars(items_stmt).all())
    total_pages = (total + page_size - 1) // page_size

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


def update_task(
    db: Session,
    current_user: User,
    task_id: int,
    payload: TaskUpdateRequest,
) -> Task:
    """Update a task if the current user is its creator or assignee."""
    task = _get_task_or_404(db, task_id)
    authorize(current_user, PolicyAction.TASK_UPDATE, task)

    updates = payload.model_dump(exclude_unset=True)

    if "assignee_id" in updates:
        assignee_id = updates["assignee_id"]
        if assignee_id is not None:
            assignee = db.get(User, assignee_id)
            if assignee is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Assignee not found",
                )

            is_project_member = any(
                member.user_id == assignee_id
                for member in task.project.members
            )
            if not is_project_member:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Assignee must be a member of the project",
                )
        task.assignee_id = assignee_id

    if "title" in updates:
        task.title = updates["title"]
    if "description" in updates:
        task.description = updates["description"]
    if "status" in updates:
        requested_status = updates["status"].value
    else:
        requested_status = None
    if "priority" in updates:
        task.priority = updates["priority"].value
    if "due_date" in updates:
        task.due_date = updates["due_date"]

    if requested_status is not None:
        if requested_status == "Completed":
            authorize(current_user, PolicyAction.TASK_COMPLETE, task)
        task.status = requested_status

    db.commit()
    db.refresh(task)
    return task


def delete_task(
    db: Session,
    current_user: User,
    task_id: int,
) -> None:
    """Delete a task if the current user owns the project and the task is Todo."""
    task = _get_task_or_404(db, task_id)
    authorize(current_user, PolicyAction.TASK_DELETE, task)
    db.delete(task)
    db.commit()


def get_task(
    db: Session,
    current_user: User,
    task_id: int,
) -> Task:
    """Return a task if the current user is a member of its project."""
    task = _get_task_or_404(db, task_id)
    authorize(current_user, PolicyAction.PROJECT_READ, task.project)
    return task
