# Step-by-Step Implementation Plan

Follow the phases in order. Do not start a later phase while the current phase has unresolved blocking failures.

## Phase 0 — Repository and project context
- [x] Create local project folder and Git repository.
- [x] Configure Git user identity.
- [x] Create GitHub repository and connect `origin`.
- [x] Create `.gitignore`.
- [x] Commit initial `.gitignore`.
- [x] Push `main` to GitHub.
- [x] Add this context pack to the repository.
- [x] Verify clean Git status after adding documents.

## Phase 1 — Backend foundation
- Create Python virtual environment.
- Add dependency manifest and install FastAPI, Uvicorn, SQLAlchemy, Alembic, PostgreSQL driver, Pydantic settings, JWT/password hashing dependencies, and Pytest.
- Create minimal FastAPI app with health endpoint.
- Add configuration via environment variables and `.env.example`.
- Add initial backend tests.
- Confirm app starts and tests pass.

## Phase 2 — Database foundation
- Configure PostgreSQL in Docker via Docker Compose (mandatory).
- Add SQLAlchemy 2.x base/session setup with timezone-aware UTC timestamps.
- Add User, Project (no status field), ProjectMember, and Task models (`Todo`/`In Progress`/`Completed`, `Low`/`Medium`/`High`, optional `due_date`).
- Configure Alembic.
- Generate and apply initial migration.
- Test database connectivity and constraints.

## Phase 3 — Authentication
- User registration with normalized unique email.
- Argon2 password hashing and verification.
- Login and JWT creation/validation.
- Current-user dependency and `/api/auth/me`.
- Tests: registration, duplicate email, valid login, invalid password, invalid/expired token.

## Phase 4 — Central PBAC engine
- Implement authorization exception and central `authorize(user, action, resource)`.
- Implement all seven required policies.
- Ensure unknown actions deny by default.
- Unit-test every policy for allowed and denied cases.
- Do not proceed until policy tests pass.

## Phase 5 — Projects and membership
- Create/list/view/update/delete projects.
- Automatically add owner as member.
- Add/list/remove members: only owner manages members; owner cannot remove themselves; block removal with `409` if assigned tasks exist.
- Ensure only members can view project details and tasks (`403` for non-members).
- Tests for ownership and membership boundaries.

## Phase 6 — Tasks
- Create/list/view/update/delete tasks.
- Validate project membership and assignee membership.
- Implement status (`Todo`, `In Progress`, `Completed`), priority (`Low`, `Medium`, `High`), and optional `due_date` validation.
- Implement search, filters, and pagination.
- Enforce task update/delete/completion PBAC policies (`Completed` requires assignee, non-empty `title` and `description`, and creator or assignee actor).
- Tests for all allowed/denied paths and task state transitions.

## Phase 7 — Dashboard
- Implement counts for visible projects and their tasks.
- Derive active projects from tasks (at least one task not `Completed`; projects with no tasks or all tasks `Completed` are inactive).
- Ensure counts respect the authenticated user's project visibility.
- Add tests for empty data, no-task projects, and mixed task states.

## Phase 8 — Frontend foundation and flows
- Create React + Vite app.
- Add API client and auth state handling.
- Build register/login.
- Build project list/create/detail and member management.
- Build task list/create/edit/status controls and filters.
- Build dashboard.
- Add loading, empty, validation, and error states.
- Verify responsive behavior.

## Phase 9 — Docker and integration
- Add backend Dockerfile.
- Add frontend Dockerfile if serving via container.
- Add PostgreSQL, backend, and frontend services in Compose.
- Add health checks and persistent database volume.
- Verify fresh clone -> environment setup -> compose startup -> migration -> working app.

## Phase 10 — Final quality and submission
- Run full backend test suite.
- Run frontend lint/build/tests available.
- Verify all seven PBAC policies.
- Verify migration from an empty database.
- Review secrets and `.gitignore`.
- Complete README and `.env.example`.
- Add screenshots/demo notes if useful.
- Commit in logical units and push to GitHub.
- Review assignment checklist line by line before submission.

## Working cadence
For each phase, use this loop:
1. Ask the coding agent to inspect current state.
2. Agree on one small implementation task.
3. Implement only that task.
4. Review the diff.
5. Run focused checks.
6. Fix failures.
7. Update `docs/PROGRESS.md`.
8. Commit when the unit is stable.
