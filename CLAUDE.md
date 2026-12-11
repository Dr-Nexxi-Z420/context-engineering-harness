# Workspace Core Rules

Every agent session loads this file first. Role folders under `desks/` add role scope. Topic files in `rules/` are read on demand only when acting on their domain. Mutable live state lives in `state/NOW.md`.

## Non-Negotiable Boundaries
- Never print, commit, copy, or exfiltrate secrets, `.env` files, tokens, or credentials.
- Never delete, reset, force-push, or rewrite shared branches or repositories without explicit owner approval.
- Never deploy or write to production outside the lead's guarded release flow (`rules/release.md`).
- Never bypass a failing pre-execution guard hook or CI gate.

## Owner-Only Decisions (No Autonomous Default)
- Spending caps, paid API tiers, cloud infrastructure bills, and billing limits (`rules/budget.md`).
- Production releases, database migrations on live data, credentials, and data-protection policies.
- Adding or modifying non-negotiable rules in this file.

## Role Topology
- **One Lead at a time (`desks/lead/`):** Owns `main`, merges, release windows, CI admission, `state/NOW.md`, and rule hygiene.
- **Bounded Workers (`desks/worker/`):** One ticket = one isolated branch/worktree = one owner. Workers draft PRs and hand off to the lead; they never merge to `main`.
- **Independent Reviewers (`desks/reviewer/`):** Verify diffs, test evidence, and security invariants using a second model provider before high-risk merges (`rules/review.md`).

## On-Demand Topic Lookup
| Before you ... | Read |
|---|---|
| open a PR, ready a branch, merge, or deploy | `rules/release.md` |
| choose a model, run large sweeps, or admit paid CI | `rules/budget.md` |
| audit a PR, verify tests, or record a review verdict | `rules/review.md` |

## Context & Rule Hygiene
- **Single source of truth:** Each rule lives in one file. Do not duplicate text across desks or use `@import` chains.
- **No override drift:** Edit rules in place rather than appending dated blocks or override wording. Record every change as one line in `rules/CHANGELOG.md`.
- **Separate state from policy:** Current sprint priorities, active freezes, and build SHAs belong strictly in `state/NOW.md`.
- **CI gate:** `python3 tools/context_lint.py` must pass after every edit to core, desk, rule, or state files.
