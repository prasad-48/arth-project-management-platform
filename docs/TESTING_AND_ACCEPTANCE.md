# Testing and Acceptance Checklist

## Backend foundation
- [ ] Health endpoint returns success.
- [ ] Invalid configuration fails with a clear error.
- [ ] PostgreSQL runs in Docker Compose and database connection works.
- [ ] Alembic can create a fresh schema.

## Authentication
- [ ] User can register.
- [ ] Duplicate email is rejected.
- [ ] Password is stored as an Argon2 hash.
- [ ] Valid login returns a JWT.
- [ ] Invalid password is rejected.
- [ ] Protected route rejects missing/invalid/expired token.
- [ ] API never returns password hash.

## PBAC — mandatory policy tests
- [ ] Non-member cannot view project details or project tasks (`403`).
- [ ] Member can view project.
- [ ] Non-owner cannot update project (`403`).
- [ ] Owner can update project.
- [ ] Non-owner cannot delete project (`403`).
- [ ] Owner can delete project.
- [ ] Non-owner cannot add or remove project members (`403`).
- [ ] Non-member cannot create task (`403`).
- [ ] Member can create task.
- [ ] User who is neither creator nor assignee cannot update task (`403`).
- [ ] Creator can update task.
- [ ] Assignee can update task.
- [ ] Non-owner cannot delete task (`403`).
- [ ] Owner cannot delete task when status is not `Todo` (`403`).
- [ ] Owner can delete task when status is `Todo`.
- [ ] Task without assignee cannot transition to `Completed` (`403`).
- [ ] Task missing required information (`title` or `description`) cannot transition to `Completed` (`403`).
- [ ] User who is neither creator nor assignee cannot transition a complete, assigned task to `Completed` (`403`).
- [ ] Complete, assigned task can transition to `Completed` by creator or assignee.
- [ ] Unknown PBAC action is denied (`403`).

## Projects and members
- [ ] New project owner is automatically a member.
- [ ] Member can see their projects and project tasks.
- [ ] Non-member cannot view private project details or project tasks (`403`).
- [ ] Only owner can update/delete project and manage members.
- [ ] Owner cannot remove themselves (HTTP `409` Conflict).
- [ ] Duplicate membership is prevented (`409`).
- [ ] Removing a member with assigned tasks is blocked with `409 Conflict` until tasks are reassigned; removal succeeds once reassigned.

## Tasks and dashboard
- [ ] Task title, status (`Todo`, `In Progress`, `Completed`), and priority (`Low`, `Medium`, `High`) are validated; `due_date` is optional.
- [ ] All stored/returned timestamps are timezone-aware UTC.
- [ ] Assignee must be a project member.
- [ ] Missing project or task returns `404`.
- [ ] Unauthenticated requests return `401`.
- [ ] Search works.
- [ ] Project/status/priority filters work.
- [ ] Pagination has bounded page size and correct totals.
- [ ] Dashboard counts are scoped to the authenticated user's visible projects.
- [ ] Active project count includes only visible projects with at least one task not `Completed` (projects with no tasks or all tasks `Completed` are inactive).
- [ ] Empty dashboard returns zero counts rather than errors.

## Frontend
- [ ] Register and login work.
- [ ] Protected pages require authentication.
- [ ] User can create and view permitted projects.
- [ ] User can create and manage permitted tasks.
- [ ] Filters and pagination work.
- [ ] API errors are shown clearly.
- [ ] Loading and empty states are present.
- [ ] Layout works at desktop and mobile widths.

## Docker and submission
- [ ] Fresh environment can start with documented commands.
- [ ] PostgreSQL data persists across container restart.
- [ ] Migrations run from a clean database.
- [ ] No secrets are committed.
- [ ] README contains setup, environment, migration, test, and run instructions.
- [ ] Full backend tests pass.
- [ ] Frontend build passes.
- [ ] GitHub repository contains the final implementation.
