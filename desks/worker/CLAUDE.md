# Desk: Isolated Worker

Scoped to one ticket on one isolated branch/worktree.

## Rules
- Edit only files within your assigned ticket scope.
- Never push to `main`, never merge PRs, and never modify `CLAUDE.md`, `rules/`, or `state/NOW.md`.
- Run targeted local tests first; avoid triggering duplicate CI runs on an active branch head.
- Keep tests focused (1–3 targeted tests per ticket covering the invariant changed).
- Return a concise handoff with branch name, commit SHA, exact commands executed, and observed outputs.
