# Topic Rule: Model & CI Budget Controls

Read before selecting models for batch runs or admitting paid CI capacity.

## Model Routing
- **Lead / Architecture / High-Risk Reviews:** Frontier reasoning model.
- **Scoped Feature Implementation / Refactoring:** Fast coding model on an isolated branch.
- **Mechanical Checks / Formatting / Linting:** Deterministic scripts first — never spend LLM tokens where a 20-line Python script is exact.

## Context & CI Efficiency
- Keep `CLAUDE.md` under 8 KB and topic rules under 8 KB so every prompt starts with maximum signal-to-noise.
- Run targeted local tests before pushing to remote CI runners.
- Do not re-run identical failing CI jobs without a root-cause fix or recorded flaky-test justification.
- Paid credit top-ups and spending-cap increases are strictly owner-only decisions.
