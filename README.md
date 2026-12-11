# Context Engineering Harness

A production-oriented, zero-dependency governance and context-architecture template for teams shipping software with parallel coding agents (**Claude Code**, **Codex**, **Gemini**, **Cursor**).

Instead of stuffing every policy, runbook, and status update into a single bloated `AGENTS.md` or `CLAUDE.md` that silently drifts and wastes tokens, this harness enforces **tiered, budgeted context loading** backed by automated CI linting and pre-execution safety hooks.

---

## Why This Exists

When multi-agent codebases scale past a few dozen PRs, monolithic prompt files break down in predictable ways:

| Failure Mode | Monolithic `AGENTS.md` | Budgeted Split-Context Harness |
|---|---|---|
| **Instruction dilution** | 250+ lines loaded into every turn; critical invariants buried in the middle | Core `CLAUDE.md` hard-capped at **≤ 80 lines / 8 KB** |
| **Role leakage** | Workers see release/deploy instructions they shouldn't run | Role-scoped `desks/<role>/CLAUDE.md` + `overlay.json` (**≤ 60 lines / 5 KB**) |
| **Stale overrides** | Dated patches (`"supersedes Oct rule..."`) contradict earlier lines | Banned override-drift words (`supersedes`, `replaces`, `lifts`, `suspended`) enforced in CI |
| **State pollution** | Mutable sprint status mixed into permanent rules | Runtime state isolated in `state/NOW.md` (**≤ 15 lines**) |
| **Accidental CI cancellation** | Parallel agents push to active PR branches or merge without authority | Pure-stdlib `PreToolUse` hook (`tools/pre_tool_guard.py`) enforces lead-only merges and protects in-flight CI |

---

## Architecture

```mermaid
flowchart TD
    A["AGENTS.md (<= 10 lines)\nUniversal Entry Router"] --> B["CLAUDE.md (<= 80 lines / 8 KB)\nCore Non-Negotiable Rules"]
    B --> C1["desks/lead/\nCoordinator Overlay (<= 5 KB)"]
    B --> C2["desks/worker/\nIsolated Builder (<= 25 lines)"]
    B --> C3["desks/reviewer/\nCross-Provider Reviewer (<= 5 KB)"]
    B --> D["rules/*.md (<= 120 lines / 8 KB each)\nOn-Demand Topic Modules"]
    B --> E["state/NOW.md (<= 15 lines)\nMutable Runtime State"]
    F["tools/context_lint.py\nCI Budget & Drift Gate"] -. validates .-> B
    F -. validates .-> C1
    F -. validates .-> D
    F -. validates .-> E
    G["tools/pre_tool_guard.py\nPreToolUse Shell Guard"] -. guards .-> C1
    G -. guards .-> C2
```

### Repository Layout

```text
context-engineering-harness/
├── AGENTS.md                  # Minimal router for non-Claude coding agents
├── CLAUDE.md                  # Hard-capped (<8 KB) core rules loaded by every session
├── desks/
│   ├── lead/                  # Coordinator role instructions + overlay.json
│   ├── worker/                # Isolated branch builder instructions + overlay.json
│   └── reviewer/              # Independent cross-provider reviewer + overlay.json
├── rules/
│   ├── release.md             # On-demand release & merge gates
│   ├── budget.md              # Model selection, token & CI spend controls
│   ├── review.md              # Two-provider verification & evidence rules
│   ├── CHANGELOG.md           # Record file: rule edits (old -> new + rationale)
│   ├── CONTRADICTIONS.md      # Record file: resolved rule conflicts
│   └── MAP.md                 # Record file: traceability map from legacy specs
├── state/
│   └── NOW.md                 # Externalized mutable operational state (<= 15 lines)
├── tools/
│   ├── context_lint.py        # Context-budget, drift-word, @import & overlay linter
│   ├── context_budget_report.py # Exact byte & token footprint per agent role
│   └── pre_tool_guard.py      # Fail-open PreToolUse shell guard (lead lock + CI safety)
├── tests/
│   ├── test_context_lint.py   # Linter unit & regression tests
│   └── test_pre_tool_guard.py # Shell-chain parser, lead-lock & CI-guard tests
└── .github/workflows/ci.yml   # Runs linter + pytest on every push/PR
```

---

## Quickstart

Requires **Python 3.11+** (zero third-party runtime dependencies; `pytest` only for tests).

```bash
# 1. Lint context budgets, banned drift words, @imports, and desk overlays
python3 tools/context_lint.py

# 2. Measure exact loaded context footprint per role
python3 tools/context_budget_report.py

# 3. Smoke-test the PreToolUse safety hook
echo '{"tool_input":{"command":"git push origin main"},"session_id":"worker-2"}' \
  | GUARD_LEAD_SESSION_FILE=/tmp/nonexistent python3 tools/pre_tool_guard.py

# 4. Run the full test suite
pytest -q
```

---

## Design Principles

1. **One rule lives in one place.** Topic modules (`rules/*.md`) are loaded on demand via the core lookup table—never duplicated across desks and never pulled in via silent `@import` chains.
2. **Rules are timeless; state is ephemeral.** Live branch names, freeze windows, and active releases belong strictly in `state/NOW.md`.
3. **Hooks fail open on infrastructure errors, fail closed on policy violations.** `tools/pre_tool_guard.py` enforces bounded lookup timeouts and logs errors rather than wedging an engineer's terminal if `gh` or network calls hang, while recursively inspecting chained shell segments (`&&`, `||`, `;`, `|`, `bash -c`, `eval`).
4. **Measure context like production latency.** Every role's startup prompt budget is auditable in bytes and estimated tokens via `tools/context_budget_report.py`.

---

## License

MIT — see [LICENSE](LICENSE).
