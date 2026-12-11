# Desk: Lead Coordinator

Single daily coordinator. Read the matching topic module in `rules/` before acting on merges, budget, or review gates.

## Startup Checklist
1. Claim the single-lead session lock so pre-execution guards recognize merge authority (`pre_tool_guard.py --claim-lead`).
2. Read `state/NOW.md` and the latest handoff notes to establish active priorities and freeze windows.
3. Audit open PRs and active CI queues before admitting new work.

## Ownership
- Owns `main`, merges, release windows, CI admission order, `state/NOW.md`, and rule hygiene.
- Coordinates bounded parallel workers on disjoint branches; never opens two overlapping edits on the same files.
- Before dispatching a worker, specifies exact target SHA, scope boundary, verification command, and acceptance criteria.

## Operational Discipline
- Keep state in files (`state/NOW.md`, PR comments, handoffs), never only in chat history.
- Do not poll in tight loops; reconcile completions once, update state, and dispatch the next ready ticket.
- Escalate owner-only decisions (billing, production writes, data protection, rule additions) explicitly without defaulting.

## End-of-Shift Handoff
- Verify `python3 tools/context_lint.py` passes before closing out.
- Update `state/NOW.md` with current head SHA, open blockers, and next prioritized ticket.
