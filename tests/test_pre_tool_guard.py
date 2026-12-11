from __future__ import annotations

from tools.pre_tool_guard import decide


def _no_runs(_branch: str) -> list[int]:
    return []


def _active_run(branch: str) -> list[int]:
    return [987654] if branch.startswith("gate/") else []


def test_worker_blocked_from_merging_when_lead_lock_active():
    ok, reason = decide(
        "gh pr merge 42 --squash",
        session_id="worker-1",
        lead_session="lead-today",
        runs_in_flight=_no_runs,
    )
    assert not ok
    assert "restricted to active lead session" in reason


def test_lead_allowed_to_merge():
    ok, _ = decide(
        "gh pr merge 42 --squash",
        session_id="lead-today",
        lead_session="lead-today",
        runs_in_flight=_no_runs,
    )
    assert ok


def test_force_push_to_main_blocked_even_for_lead():
    ok, reason = decide(
        "git push --force origin main",
        session_id="lead-today",
        lead_session="lead-today",
        runs_in_flight=_no_runs,
    )
    assert not ok
    assert "force-push" in reason


def test_push_to_guarded_branch_blocked_while_ci_in_flight():
    ok, reason = decide(
        "git push origin gate/123-fix",
        session_id="worker-1",
        lead_session="lead-today",
        runs_in_flight=_active_run,
    )
    assert not ok
    assert "987654" in reason


def test_push_to_guarded_branch_allowed_with_explicit_fixes_run_override():
    ok, _ = decide(
        "git push origin gate/123-fix # fixes-run:987654",
        session_id="worker-1",
        lead_session="lead-today",
        runs_in_flight=_active_run,
    )
    assert ok


def test_chained_subshell_cannot_bypass_lead_merge_guard():
    ok, reason = decide(
        "echo hi && bash -c 'cd /tmp && gh pr merge 99'",
        session_id="worker-2",
        lead_session="lead-today",
        runs_in_flight=_no_runs,
    )
    assert not ok
    assert "gh pr merge" in reason


def test_pr_ready_blocked_when_ci_active_on_pr_branch():
    ok, reason = decide(
        "gh pr ready 77",
        session_id="lead-today",
        lead_session="lead-today",
        runs_in_flight=_active_run,
        pr_branch=lambda pr: "gate/77-feature" if pr == "77" else None,
    )
    assert not ok
    assert "in flight" in reason


def test_dry_run_push_is_always_allowed():
    ok, _ = decide(
        "git push --dry-run origin gate/123-fix",
        session_id="worker-1",
        lead_session="lead-today",
        runs_in_flight=_active_run,
    )
    assert ok


def test_fail_open_when_lookup_returns_none():
    ok, _ = decide(
        "git push origin gate/123-fix",
        session_id="worker-1",
        lead_session="lead-today",
        runs_in_flight=lambda _branch: None,
    )
    assert ok
