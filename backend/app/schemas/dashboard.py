from pydantic import BaseModel


class DashboardStatsResponse(BaseModel):
    """Aggregate statistics scoped to projects visible to the authenticated user."""

    total_projects: int
    active_projects: int
    total_tasks: int
    completed_tasks: int
    pending_tasks: int
