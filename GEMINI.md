# ARTH Project — Persistent Instructions for Antigravity / Gemini

Read this file and `AGENTS.md` before making any project changes. Then read the relevant documents in `docs/`.

## Mission
Build the ARTH Project Management Platform assignment: a Jira/Trello-inspired full-stack application. The goal is a reliable, understandable, demonstrable submission—not an unnecessarily complex enterprise system.

## Non-negotiable requirements
1. Backend: Python + FastAPI.
2. Frontend: React + Vite, JavaScript (not TypeScript unless the owner explicitly changes this decision).
3. Database: PostgreSQL.
4. ORM/migrations: SQLAlchemy 2.x + Alembic.
5. Authentication: JWT; password hashing with Argon2.
6. Authorization: **centralized Policy-Based Access Control (PBAC), not RBAC**.
7. Tests: Pytest for backend; frontend tests where practical.
8. Containerization: Docker + Docker Compose.
9. Deliverables: working source, migrations, tests, `.env.example`, README with setup/run instructions, and clear explanation of authorization policies.

## Critical PBAC rule
Do not add roles such as `admin`, `manager`, `member`, or role-permission matrices as the authorization mechanism. Implement one centralized interface:

```python
authorize(user, action, resource) -> None
```

The policy engine evaluates the actual user, action, and resource/context. It should raise a consistent authorization exception when access is denied. Route handlers must call the policy engine rather than reimplementing permission checks.

Required policies are listed in `docs/ARCHITECTURE.md` and must be covered by tests.

## Working method
- Work in small, reviewable steps. Do not generate the whole application in one pass.
- Before editing, inspect the existing files and report what will change.
- Make only the requested change; do not overwrite unrelated working code.
- After each backend feature, run focused tests and then the full backend test suite when sensible.
- After each frontend feature, run lint/build/tests available in the project.
- Never claim a command or test passed unless it was actually run and its output supports that claim.
- If something fails, diagnose the actual error before changing code.
- Prefer simple, readable code and explicit names over clever abstractions.
- Keep API contracts and assumptions documented.
- Do not invent assignment requirements. If a detail is unclear, identify it and ask the project owner or mark a reasonable assumption explicitly.

## Security rules
- Never commit `.env`, passwords, JWT secrets, tokens, database dumps, or credentials.
- Use environment variables and `.env.example` with placeholders only.
- Hash passwords with Argon2; never store plaintext passwords.
- Validate inputs and enforce authorization server-side. Hiding a frontend button is not authorization.
- Do not expose password hashes, JWT secrets, or sensitive internal errors in API responses.
- Use parameterized ORM queries; do not build SQL with unsafe string concatenation.
- Validate task assignees against project membership.
- Add tests for both allowed and denied access paths.

## Git rules
- Keep `main` stable.
- Use small commits with meaningful messages.
- Before committing, inspect `git status` and the diff.
- Never force-push or rewrite history unless explicitly asked.
- Do not commit generated virtual environments, `node_modules`, build output, or secrets.

## Completion checklist for every task
1. State the files inspected.
2. State the files changed and why.
3. Provide exact commands to run.
4. Run the relevant checks if tool access allows.
5. Report actual results and any remaining issue.
6. Update `docs/PROGRESS.md` and, if needed, `docs/DECISIONS.md`.

## Source of truth
If instructions conflict, use this priority:
1. The original ARTH assignment supplied by the project owner.
2. `docs/PROJECT_BRIEF.md` and `docs/ARCHITECTURE.md`.
3. This file and `AGENTS.md`.
4. Implementation convenience.

Do not silently change the technology stack or replace PBAC with RBAC.
