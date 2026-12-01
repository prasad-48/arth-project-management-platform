# AI-Assisted Development Workflow

This project uses ChatGPT for guided planning/review and Antigravity for repository-aware implementation. Both should use the same committed context documents.

## Start-of-session prompt for Antigravity

```text
Before doing anything, read GEMINI.md, AGENTS.md, and all relevant files under docs/.
Inspect the repository tree, current Git branch, and git status.
Summarize the current project phase using docs/PROGRESS.md.
Do not modify files yet. Tell me the single next task recommended by the implementation plan.
```

## Implementation prompt template

```text
Read GEMINI.md, AGENTS.md, and the relevant architecture/progress documents first.
Current task: [describe exactly one small task].

Before editing:
1. Inspect the relevant existing files.
2. Explain the proposed changes and list the files you expect to touch.
3. Identify any assumption or ambiguity.

Then implement only this task. Do not refactor unrelated code or change the agreed stack.
Add or update tests. Run the relevant commands and report the actual output.
Update docs/PROGRESS.md if the task is verified complete.
Do not claim success for commands or tests you did not run.
Stop and report the result; do not start the next phase automatically.
```

## Review prompt for ChatGPT

```text
I am building the ARTH Project Management Platform. Use the committed project context:
GEMINI.md, AGENTS.md, docs/PROJECT_BRIEF.md, docs/ARCHITECTURE.md,
docs/IMPLEMENTATION_PLAN.md, docs/PROGRESS.md, and docs/DECISIONS.md.

Here is the current task, code/diff, command output, and test output:
[paste relevant details]

Review correctness, security, assignment compliance, PBAC enforcement, and beginner readability.
Point out concrete defects and propose the smallest safe correction.
Do not assume tests passed unless their output is included.
Give me only the next practical step.
```

## Context maintenance
- Keep these documents committed in Git so both tools can read the same source of truth.
- Update `PROGRESS.md` after verified milestones.
- Add a decision to `DECISIONS.md` when a meaningful architecture or domain choice is made.
- If the assignment wording differs from a proposed assumption, the assignment wins and the documents must be corrected.
- At the beginning of a new chat, provide the GitHub repository URL and the latest `PROGRESS.md` contents or upload the context pack if repository access is unavailable.
