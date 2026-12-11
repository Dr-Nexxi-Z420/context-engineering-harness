# Rule Changelog

Record file (not loaded into agent startup context). Every rule change appends one concise line.

| Date (UTC) | File | Change | Rationale |
|---|---|---|---|
| 2026-12-11 | `CLAUDE.md`, `desks/`, `rules/` | Split monolithic instruction spec into budgeted core, role desks, on-demand topic rules, and `state/NOW.md` | Cut per-session prompt overhead and eliminated contradictory dated overrides |
