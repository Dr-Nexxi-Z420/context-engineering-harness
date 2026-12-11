# Topic Rule: Releases & Merges

Read before marking a PR ready, merging to `main`, or deploying.

## Branch & PR Discipline
- All changes enter `main` through reviewed pull requests; direct pushes to `main` are blocked by `pre_tool_guard.py`.
- Never push new commits or toggle draft/ready on a guarded PR branch while a CI run is in flight unless explicitly tagged with `fixes-run:<run_id>`.
- Keep PRs single-purpose and revertible.

## Merge Gates
1. Required automated checks (linter, unit tests, security scan) are green on the exact head SHA.
2. Risk-tier review requirement is satisfied (`rules/review.md`).
3. Only the active lead session executes `gh pr merge`.

## Production Releases
- Production deploys require an explicit owner release-window sign-off.
- Record deployed SHA, rollback target, and post-deploy smoke-check output in the release log.
