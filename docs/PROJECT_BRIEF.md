# ARTH Project Management Platform — Project Brief

## 1. Purpose
Build a Jira/Trello-inspired project management platform for the ARTH Python Full Stack Developer assignment. Users should be able to authenticate, create and manage projects, collaborate through project membership, create and manage tasks, and view dashboard statistics.

The submission should demonstrate full-stack implementation, sound API/database design, secure authentication, centralized PBAC authorization, testing, Docker-based setup, and clear documentation.

## 2. Selected technology stack

| Layer | Choice |
|---|---|
| Backend | Python + FastAPI |
| Frontend | React + Vite, JavaScript |
| Database | PostgreSQL |
| ORM | SQLAlchemy 2.x |
| Migrations | Alembic |
| Authentication | JWT bearer tokens |
| Password hashing | Argon2 |
| Backend tests | Pytest |
| Runtime packaging | Docker + Docker Compose |
| CI bonus | GitHub Actions |

Do not change this stack without discussing it with the project owner first.

## 3. Core functional scope

### Authentication
- Register a user.
- Log in and receive a JWT access token.
- Access protected endpoints using the token.
- Store only a secure password hash, never a plaintext password.

### Projects
- Create, list, view, update, and delete projects, subject to PBAC.
- Project owner is recorded at creation.
- Owner is automatically added as a project member.
- Add and remove project members, subject to the agreed membership rules.
- A user can only see projects for which they are a member.

### Tasks
- Create tasks inside a project.
- List and view tasks.
- Update task details.
- Assign a task to a project member.
- Delete tasks only when the policy permits.
- Support filtering by project, status, and priority; support text search and pagination.
- Validate that an assignee belongs to the relevant project.

### Dashboard
Provide at least:
- Total projects visible to the authenticated user.
- Active projects.
- Total tasks in the user's visible projects.
- Completed tasks.
- Pending / incomplete tasks.

Define dashboard counting rules consistently and document them.

## 4. Required authorization model
Use **Policy-Based Access Control (PBAC)** with one central policy engine. Do not implement RBAC or role-permission tables.

The central interface is:

```python
authorize(user, action, resource) -> None
```

Required policies:
1. Project visibility: only a project member may view the project.
2. Project update: only the project owner may update it.
3. Project deletion: only the project owner may delete it.
4. Task creation: only a project member may create a task in that project.
5. Task update: only the task creator OR the task assignee may update it.
6. Task deletion: only the project owner may delete a task, and only while its status is `Todo`.
7. Task completion: a task can be moved to `Done` only when it has an assignee and all required information is complete (at minimum, title and description).

All policies must be enforced by the backend and tested for both allowed and denied outcomes.

## 5. Quality expectations
- Clear and consistent API response/error behavior.
- Input validation and sensible HTTP status codes.
- Secure password storage and JWT handling.
- No secrets committed to Git.
- Database migrations included.
- Automated tests for core workflows and all seven required policies.
- Docker Compose should make local setup straightforward.
- README should explain prerequisites, configuration, startup, migrations, tests, and key design decisions.
- UI should be usable on common desktop and mobile widths.

## 6. Out of scope unless the assignment explicitly requires it
- Multi-tenant enterprise architecture.
- Microservices.
- Kubernetes deployment.
- Payments, notifications, chat, file uploads, or real-time collaboration.
- Complex workflow builders or custom role management.

Build the required product first; only add enhancements after the mandatory scope works.
