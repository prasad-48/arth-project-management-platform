# ARTH Project Management Platform

ARTH is a full-stack project and task management application built for a Python full-stack assignment. It provides JWT authentication, project membership, centralized policy-based access control (PBAC), task workflows, search/filter/pagination, and a responsive React interface.

## Architecture

```text
React/Vite browser
       |
       | HTTP / JSON / JWT
       v
Nginx :3000 -> /api proxy -> FastAPI :8000
                               |
                               v
                         PostgreSQL :5432
```

- **Frontend:** React 19, Vite, JavaScript, plain CSS
- **Backend:** FastAPI, SQLAlchemy 2, Pydantic, Alembic, PyJWT, Argon2
- **Database:** PostgreSQL 16
- **Deployment:** Docker Compose
- **Tests:** Pytest and Node test runner

## Features

- Register, login, logout, and JWT-protected API access
- Project creation, listing, details, editing, and deletion
- Project-member addition/removal
- Task creation, editing, reassignment, optional due dates, status changes, completion, and deletion
- Task title/description search, status/priority filters, and pagination
- Dashboard totals returned by `GET /api/dashboard/stats`, scoped to accessible projects and tasks
- Centralized PBAC decisions in the backend policy engine

## Local setup

### Prerequisites

- Docker Desktop with Compose
- Optional local development: Python 3.12+ and Node.js 22+

### Docker Compose

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Open:

- Frontend: http://localhost:3000
- Backend health: http://localhost:8000/health
- Swagger API docs: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- PostgreSQL: `localhost:5432`

Docker Compose waits for PostgreSQL health before starting the backend. The backend container runs Alembic migrations before starting Uvicorn.

Stop containers:

```powershell
docker compose down
```

Remove the database volume for a clean database:

```powershell
docker compose down -v
```

### Backend-only development

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/Activate.ps1
python -m pip install -r backend/requirements.txt
Copy-Item .env.example backend/.env
cd backend
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Run backend tests:

```powershell
cd backend
python -m pytest tests -v
```

### Frontend-only development

```powershell
cd frontend
npm ci
npm run dev
```

Vite proxies `/api` to `http://localhost:8000`.

Run frontend checks:

```powershell
cd frontend
npm test
npm run lint
npm run build
```

## Environment variables

Copy `.env.example` to `.env` and replace placeholders for non-development use.

| Variable | Purpose |
|---|---|
| `APP_NAME` | FastAPI application name |
| `APP_ENV` | `development`, `test`, or `production` |
| `DEBUG` | Enables FastAPI debug behavior |
| `POSTGRES_USER` | PostgreSQL application user |
| `POSTGRES_PASSWORD` | PostgreSQL password |
| `POSTGRES_DB` | PostgreSQL database name |
| `DATABASE_URL` | Backend PostgreSQL URL for local runs outside Compose |
| `JWT_SECRET_KEY` | JWT signing secret; must be strong and at least 32 characters in production |
| `JWT_ALGORITHM` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT lifetime in minutes |

Compose automatically uses its `db` service hostname and never requires `DATABASE_URL` for container networking. Do not commit `.env` or real credentials.

## PBAC rules

Authorization is centralized in `backend/app/policies/engine.py`; routes do not implement permission checks.

| Action | Allowed actor |
|---|---|
| Project read | Project member |
| Project update | Project owner |
| Project delete | Project owner |
| Manage project members | Project owner |
| Create task | Project member |
| Update task | Task creator or current assignee |
| Delete task | Project owner, while task status is `Todo` |
| Complete task | Task creator or assignee, with assignee, title, and description present |

Unknown actions and malformed resources are denied by default.

## API summary

FastAPI exposes interactive documentation at `/docs` and `/redoc`.

Core endpoints include:

- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/auth/me`
- `POST /api/auth/logout`
- `GET/POST /api/projects`
- `GET/PATCH/DELETE /api/projects/{project_id}`
- `GET/POST /api/projects/{project_id}/members`
- `DELETE /api/projects/{project_id}/members/{user_id}`
- `GET/POST /api/projects/{project_id}/tasks`
- `GET/PATCH/DELETE /api/tasks/{task_id}`
- `GET /api/dashboard/stats`

### Task detail and dashboard responses

- `GET /api/tasks/{task_id}` returns the complete task, including project ID, creator ID, assignee ID, title, description, status, priority, optional due date, and timestamps. Project members can retrieve it; non-members receive `403`, and missing tasks return `404`.
- `GET /api/dashboard/stats` returns `total_projects`, `active_projects`, `total_tasks`, `completed_tasks`, and `pending_tasks` for the authenticated user's visible projects.

## Assumptions and trade-offs

- `GET /api/dashboard/stats` counts only projects and tasks visible to the authenticated user. A project is active when it has at least one task whose status is not `Completed`; projects with no tasks or only completed tasks are inactive.
- Task status values are `Todo`, `In Progress`, and `Completed`; priorities are `Low`, `Medium`, and `High`.
- Task completion requires an assignee and non-empty title and description.
- Task due dates are optional and represented as timezone-aware UTC datetimes in API responses.
- Assignees must already be members of the project.
- PostgreSQL port `5432`, backend port `8000`, and frontend port `3000` are exposed for local development.
- The implementation uses a modular monolith rather than separate backend microservices.
