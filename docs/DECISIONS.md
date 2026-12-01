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

## D-004 — Project owner membership
**Decision:** Project creator is the owner and is automatically added as a project member.

**Reason:** Keeps project visibility and owner access consistent.

**Status:** Proposed assumption; confirm against exact assignment wording.

## D-005 — Task assignee membership
**Decision:** An assignee must be a member of the task's project.

**Reason:** Prevents assigning project work to unrelated users.

**Status:** Proposed assumption; document and test.

## D-006 — Task completion validation
**Decision:** A task may transition to `Done` only if it has an assignee and its title and description are non-empty. The actor must also satisfy the task update policy.

**Reason:** Implements the required completion policy while preventing incomplete tasks from being marked done.

**Status:** Proposed assumption; confirm against exact assignment wording.

## D-007 — Local development and secret handling
**Decision:** Keep credentials in an untracked `.env`; commit only `.env.example` placeholders.

**Reason:** Avoid accidental credential exposure.

**Status:** Accepted.
