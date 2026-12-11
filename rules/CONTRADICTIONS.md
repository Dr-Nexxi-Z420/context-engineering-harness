# Resolved Rule Contradictions

Record file (not loaded into agent startup context). Tracks conflicts surfaced during spec decomposition and the single canonical rule kept.

| ID | Conflicting Clauses | Resolution | Canonical Home |
|---|---|---|---|
| C-01 | Legacy spec allowed workers to toggle PR ready status immediately vs. CI concurrency cancellation policy | Only toggle ready when no CI run is in flight, enforced by `tools/pre_tool_guard.py` | `rules/release.md` |
| C-02 | Sprint priorities embedded inside static `AGENTS.md` vs. immutable rule hygiene | Moved all mutable sprint status and freeze windows to `state/NOW.md` (max 15 lines) | `state/NOW.md` |
