# Instructions for AI Coding Agents

This repository is being built step by step with a human learner. Explain important decisions in plain language and avoid unexplained large code dumps.

## Before coding
- Read `GEMINI.md`.
- Read `docs/PROJECT_BRIEF.md`, `docs/ARCHITECTURE.md`, `docs/IMPLEMENTATION_PLAN.md`, and `docs/PROGRESS.md`.
- Inspect the repository tree and current Git status.
- Identify the current phase from `docs/PROGRESS.md`.
- Do not repeat completed setup steps or assume a phase is complete without evidence.

## During coding
- Implement only one logical task at a time.
- Keep backend, frontend, database, and API responsibilities separated.
- Prefer dependency injection for database sessions and authenticated users in FastAPI.
- Keep authorization logic centralized in the PBAC policy module.
- Use database constraints and validation in addition to application checks.
- Keep migrations in Alembic; do not rely on `create_all()` as the production schema-management strategy.
- Keep configuration in environment variables with safe local defaults only where appropriate.
- Add tests alongside each feature, especially for PBAC allow/deny cases.
- Avoid adding dependencies unless they solve a clear requirement; explain why they are needed.

## When handing work back
Give:
- Summary of what was implemented.
- Files created/modified.
- Commands executed and real test results.
- Manual verification steps.
- Known limitations and next single step.
- Any necessary update to `docs/PROGRESS.md` or `docs/DECISIONS.md`.

## Do not
- Build a role-based permission system.
- Put authorization only in React.
- Hard-code secrets, production URLs, or credentials.
- Skip tests for denied access.
- Silently change API response formats, database models, or architecture.
- Claim the app is complete because it starts; verify the required user flows.
