from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Project, ProjectMember, Task, TaskStatus, User
from app.schemas.dashboard import DashboardStatsResponse


def get_dashboard_stats(db: Session, current_user: User) -> DashboardStatsResponse:
    """Return dashboard counts visible through project membership.

    A project is active when it has at least one task whose status is not
    ``Completed``. Projects with no tasks or only completed tasks are inactive.
    """
    visible_project_ids = (
        select(ProjectMember.project_id)
        .where(ProjectMember.user_id == current_user.id)
    )

    total_projects = db.scalar(
        select(func.count())
        .select_from(Project)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(ProjectMember.user_id == current_user.id)
    ) or 0

    active_projects = db.scalar(
        select(func.count(func.distinct(Task.project_id)))
        .select_from(Task)
        .join(Project, Project.id == Task.project_id)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(
            ProjectMember.user_id == current_user.id,
            Task.status != TaskStatus.COMPLETED.value,
        )
    ) or 0

    task_counts = db.execute(
        select(
            func.count(Task.id),
            func.count(Task.id).filter(Task.status == TaskStatus.COMPLETED.value),
        )
        .join(Project, Project.id == Task.project_id)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(
            ProjectMember.user_id == current_user.id,
            Task.project_id.in_(visible_project_ids),
        )
    ).one()

    total_tasks = task_counts[0] or 0
    completed_tasks = task_counts[1] or 0

    return DashboardStatsResponse(
        total_projects=total_projects,
        active_projects=active_projects,
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        pending_tasks=total_tasks - completed_tasks,
    )
