# Legacy Spec Migration Map

Record file (not loaded into agent startup context). Traces each section of a legacy monolithic agent spec to its modular destination so no invariant is silently lost during refactoring.

| Legacy Section | New Canonical Location | Status |
|---|---|---|
| Core safety & secrets | `CLAUDE.md` ("Non-Negotiable Boundaries") | Kept |
| Owner approval gates | `CLAUDE.md` ("Owner-Only Decisions") | Kept |
| Coordinator queue & handoffs | `desks/lead/CLAUDE.md` | Split by role |
| Branch builder scope | `desks/worker/CLAUDE.md` | Split by role |
| Cross-provider auditing | `desks/reviewer/CLAUDE.md` + `rules/review.md` | Split by role |
| Release & CI admission | `rules/release.md` | On-demand topic |
| Model routing & cost caps | `rules/budget.md` | On-demand topic |
| Active sprint & freeze state | `state/NOW.md` | Externalized state |
