# Architecture and Domain Rules

## 1. High-level architecture

```text
React + Vite browser client
        |
        | HTTPS / JSON / JWT Bearer
        v
FastAPI application
  |-- Authentication and user dependencies
  |-- Project API
  |-- Membership API
  |-- Task API
  |-- Dashboard API
  |-- Central PBAC policy engine
  |-- SQLAlchemy repositories / models
        |
        v
PostgreSQL
```

Use a modular monolith. Keep the codebase easy to understand and test; do not split it into microservices.

## 2. Suggested backend layout

```text
backend/
  app/
    main.py
    core/
      config.py
      security.py
      dependencies.py
    db/
      session.py
      base.py
    models/
      user.py
      project.py
      project_member.py
      task.py
    schemas/
      auth.py
      user.py
      project.py
      task.py
      dashboard.py
    api/
      router.py
      routes/
        auth.py
        projects.py
        members.py
        tasks.py
        dashboard.py
    policies/
      engine.py
      project_policies.py
      task_policies.py
    services/
      auth_service.py
      project_service.py
      task_service.py
      dashboard_service.py
  alembic/
  tests/
  alembic.ini
  pyproject.toml or requirements files
  Dockerfile
```

This is a proposed layout, not a reason to create empty files prematurely. Add modules when implementing the corresponding phase.

## 3. Suggested frontend layout

```text
frontend/
  src/
    api/
    components/
    context/
    features/
      auth/
      projects/
      tasks/
      dashboard/
    pages/
    routes/
    styles/
    App.jsx
    main.jsx
  package.json
  vite.config.js
  Dockerfile
```

Use a small, understandable component structure. Avoid premature state-management complexity.

## 4. Core data model

### User
- `id`: primary key
- `name`
- `email`: unique, normalized
- `password_hash`
- `created_at`, `updated_at`: timezone-aware UTC

### Project
- `id`: primary key
- `name`
- `description` (nullable if assignment allows)
- `owner_id`: foreign key to User
- `created_at`, `updated_at`: timezone-aware UTC
- No `status` field; whether a project is active is derived from its tasks (at least one task not `Completed`).

### ProjectMember
- `id` or composite key
- `project_id`: foreign key to Project
- `user_id`: foreign key to User
- `joined_at`: timezone-aware UTC
- Unique constraint on (`project_id`, `user_id`)

### Task
- `id`: primary key
- `project_id`: foreign key to Project
- `creator_id`: foreign key to User
- `assignee_id`: nullable foreign key to User
- `title`
- `description`
- `status`: initially `Todo`; allowed values defined centrally as `Todo`, `In Progress`, `Completed`
- `priority`: allowed values defined centrally as `Low`, `Medium`, `High`
- `due_date`: optional (nullable)
- `created_at`, `updated_at`: timezone-aware UTC

Use appropriate indexes for common lookups (membership, project tasks, status, priority, assignee). Finalize exact fields after checking the original assignment.

## 5. Central PBAC contract

Implement a single policy entry point:

```python
def authorize(user, action: str, resource) -> None:
    """Raise a domain authorization exception if the policy denies access."""
```

Routes/services should call this entry point. Policy logic should not be scattered across route handlers or duplicated in React.

### Required policy matrix

| Action | Resource | Allow condition |
|---|---|---|
| `project.read` | Project | User is a member of that project |
| `project.update` | Project | User is the project owner |
| `project.delete` | Project | User is the project owner |
| `project.manage_members` | Project | User is the project owner (add/remove members) |
| `task.create` | Project | User is a member of the project |
| `task.update` | Task | User is task creator OR current assignee |
| `task.delete` | Task | User is project owner AND task status is `Todo` |
| `task.complete` | Task | Actor is task creator OR assignee AND task has an assignee AND title and description are non-empty |

The `task.complete` policy enforces both actor permission (creator or assignee) and required resource state (assignee, non-empty `title`, non-empty `description`) when moving a task to `Completed`.

### Important implementation guidance
- Use explicit action constants or an enum to avoid typo-driven policy gaps.
- Unknown actions must be denied by default.
- Missing or malformed resources must not accidentally grant access.
- Raise a consistent exception; map it to HTTP `403` when PBAC denies access (and `404` when the resource does not exist).
- Keep policy evaluation testable without making HTTP requests.
- Keep authorization separate from business logic; never implement RBAC or generic roles.

## 6. Confirmed domain rules
1. Project creator becomes `owner_id` and is automatically added as a project member.
2. Only the owner can update/delete project details and add/remove project members.
3. The owner cannot remove themselves while they own the project.
4. Only project members can view project details and tasks.
5. An assignee must already be a member of the project.
6. Removing a member who has assigned tasks is blocked with HTTP `409 Conflict` until those tasks are reassigned.
7. Project deletion removes dependent membership and task records through explicit service logic or configured database cascades.
8. A task can be marked `Completed` only if assignee, `title`, and `description` are present, and only by the task creator or current assignee.
9. Active projects (for dashboard statistics) are derived from tasks: a project is active if it has at least one task whose status is not `Completed`. A project with no tasks or all tasks `Completed` is inactive; `Project` has no `status` field.
10. Task statuses are `Todo`, `In Progress`, and `Completed`. Task priorities are `Low`, `Medium`, and `High`. `due_date` is optional. All timestamps are timezone-aware UTC.
11. PostgreSQL runs in Docker, and Docker Compose is mandatory.

## 7. Suggested API surface

Exact paths and payloads may be adjusted to the assignment, but keep them consistent and document them.

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/auth/register` | Register |
| POST | `/api/auth/login` | Login |
| GET | `/api/auth/me` | Current user |
| POST | `/api/projects` | Create project |
| GET | `/api/projects` | List user's projects |
| GET | `/api/projects/{project_id}` | Project details |
| PATCH | `/api/projects/{project_id}` | Update project |
| DELETE | `/api/projects/{project_id}` | Delete project |
| GET | `/api/projects/{project_id}/members` | List members |
| POST | `/api/projects/{project_id}/members` | Add member |
| DELETE | `/api/projects/{project_id}/members/{user_id}` | Remove member |
| POST | `/api/projects/{project_id}/tasks` | Create task |
| GET | `/api/tasks` | Search/filter/paginate tasks |
| GET | `/api/tasks/{task_id}` | Task details |
| PATCH | `/api/tasks/{task_id}` | Update task |
| DELETE | `/api/tasks/{task_id}` | Delete task |
| GET | `/api/dashboard/stats` | Dashboard statistics |

Use a consistent pagination contract, such as `page` and `page_size`, with bounded page size. Use query parameters for `search`, `project_id`, `status`, and `priority`.

## 8. Error handling
Use consistent responses:
- `401`: unauthenticated (missing/invalid/expired authentication).
- `403`: authenticated but PBAC denied.
- `404`: missing resource.
- `409`: conflict (duplicate email, duplicate membership, blocked member removal with assigned tasks).
- `422`: request validation failed.

Do not leak stack traces, secrets, or internal database details to clients.
