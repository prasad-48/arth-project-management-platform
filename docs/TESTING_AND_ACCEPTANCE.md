# Testing and Acceptance Checklist

## Backend foundation
- [ ] Health endpoint returns success.
- [ ] Invalid configuration fails with a clear error.
- [ ] Database connection works.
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
- [ ] Non-member cannot view project.
- [ ] Member can view project.
- [ ] Non-owner cannot update project.
- [ ] Owner can update project.
- [ ] Non-owner cannot delete project.
- [ ] Owner can delete project.
- [ ] Non-member cannot create task.
- [ ] Member can create task.
- [ ] User who is neither creator nor assignee cannot update task.
- [ ] Creator can update task.
- [ ] Assignee can update task.
- [ ] Non-owner cannot delete task.
- [ ] Owner cannot delete task when status is not `Todo`.
- [ ] Owner can delete task when status is `Todo`.
- [ ] Task without assignee cannot transition to `Done`.
- [ ] Task missing required information cannot transition to `Done`.
- [ ] Complete, assigned task can transition to `Done` only when actor also passes update authorization.
- [ ] Unknown PBAC action is denied.

## Projects and members
- [ ] New project owner is automatically a member.
- [ ] Member can see their projects.
- [ ] Non-member does not see private project data.
- [ ] Only owner can update/delete project.
- [ ] Member-management rules are enforced.
- [ ] Duplicate membership is prevented.
- [ ] Removing a member handles their assigned tasks according to the documented decision.

## Tasks and dashboard
- [ ] Task title and required fields are validated.
- [ ] Assignee must be a project member.
- [ ] Search works.
- [ ] Project/status/priority filters work.
- [ ] Pagination has bounded page size and correct totals.
- [ ] Dashboard counts are scoped to the authenticated user's visible projects.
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
