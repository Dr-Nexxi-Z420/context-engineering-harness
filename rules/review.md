# Topic Rule: Verification & Two-Provider Review

Read before auditing a PR or approving a high-risk change.

## Risk Tiers
- **Tier 1 (High Risk):** Auth, cryptography, database migrations, LLM safety contracts, production infra, or rule changes. Requires an independent second-provider review (`desks/reviewer/`) plus deterministic tests.
- **Tier 2 (Standard):** Feature logic, API handlers, and non-trivial UI behavior. Requires green automated tests and diff inspection at the exact head SHA.

## Evidence Standard
- Every verification report states **where** tests ran (local vs. CI), the exact **commit SHA**, and the **commands executed**.
- Never infer passing status from stale runs or unverified summaries.
- Findings must cite exact file paths, line numbers, and reproducible failure conditions.
