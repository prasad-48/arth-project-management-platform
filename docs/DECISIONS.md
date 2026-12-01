# Architecture Decision Log

Record important choices here so that future coding sessions do not silently change direction.

## D-001 — Selected stack
**Decision:** FastAPI, React + Vite (JavaScript), PostgreSQL, SQLAlchemy 2.x, Alembic, JWT, Argon2, Pytest, Docker Compose.

**Reason:** Meets the assignment's recommended stack and provides a practical full-stack implementation path.

**Status:** Accepted.

## D-002 — Authorization model
**Decision:** Centralized PBAC only; no RBAC implementation.

**Required interface:** `authorize(user, action, resource)`.

**Reason:** The assignment explicitly requires policy-based authorization.

**Status:** Accepted; implementation pending.

## D-003 — Application architecture
**Decision:** Modular monolith with separated API, services, models, schemas, and policy modules.

**Reason:** Easier to implement, test, run, and explain than microservices for this assignment.

**Status:** Accepted.

## D-004 — Project owner membership and project access
**Decision:** Project creator becomes `owner_id` and is automatically added as a project member. Only the owner can update/delete the project and add/remove members. The owner cannot remove themselves. Only project members can view project details and tasks.

**Reason:** Keeps project visibility, ownership, and membership boundaries consistent and enforced via PBAC.

**Status:** Accepted.

## D-005 — Task assignee membership and member removal
**Decision:** An assignee must be a member of the task's project. Removing a project member who still has assigned tasks is blocked with HTTP `409 Conflict` until those tasks are reassigned.

**Reason:** Prevents assigning project work to unrelated users and avoids silently orphaning assigned tasks.

**Status:** Accepted.

## D-006 — Task completion validation
**Decision:** A task may transition to `Completed` only if it has an assignee and its `title` and `description` are non-empty. Only the task creator or current task assignee can complete it (satisfying `task.update` and `task.complete`).

**Reason:** Implements the required completion policy while preventing incomplete or unauthorized tasks from being marked completed.

**Status:** Accepted.

## D-007 — Local development and secret handling
**Decision:** Keep credentials in an untracked `.env`; commit only `.env.example` placeholders.

**Reason:** Avoid accidental credential exposure.

**Status:** Accepted.

## D-008 — PostgreSQL in Docker Compose
**Decision:** PostgreSQL runs in Docker, and Docker Compose is mandatory for database and full-stack runtime.

**Reason:** Ensures a consistent PostgreSQL environment across local development, testing, and submission verification.

**Status:** Accepted.

## D-009 — Task statuses, priorities, due dates, and timestamps
**Decision:** Task statuses are `Todo`, `In Progress`, and `Completed`. Task priorities are `Low`, `Medium`, and `High`. `due_date` is optional. All timestamps are timezone-aware UTC.

**Reason:** Establishes a clear, fixed domain vocabulary and avoids timezone ambiguity.

**Status:** Accepted.

## D-010 — Active project derivation
**Decision:** An active project is derived from its tasks: a project is active if it has at least one task whose status is not `Completed`. A project with no tasks (or all tasks `Completed`) is inactive. Do not add a separate project `status` field.

**Reason:** Keeps dashboard counts accurate and avoids redundant state on `Project`.

**Status:** Accepted.

## D-011 — HTTP status codes for auth, PBAC, and conflicts
**Decision:** Use `401` for unauthenticated requests, `403` for PBAC-denied requests, `404` for missing resources, `409` for conflicts (such as duplicate email, duplicate membership, or blocked member removal), and `422` for validation errors.

**Reason:** Makes PBAC denials explicit and keeps API error behavior predictable.

**Status:** Accepted.
