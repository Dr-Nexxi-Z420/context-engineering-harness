#!/usr/bin/env python3
"""Fail-open PreToolUse shell guard for multi-agent git / CI workflows.

Enforces three deterministic safety invariants before an agent executes a shell command:
  1. Single-lead merge authority: `gh pr merge` and pushes targeting `main` / `master`
     are allowed only for the session holding `GUARD_LEAD_SESSION_FILE` (if set).
  2. Force-push protection: `git push --force` / `-f` targeting protected branches
     (`main`, `master`, or `release/*`) is blocked unconditionally.
  3. In-flight CI protection: `git push` to guarded PR branches (e.g. `gate/*`, `pr/*`)
     or `gh pr ready` / `gh pr reopen` is refused while a pull_request CI workflow run
     is queued/in_progress on that branch — unless the command includes `fixes-run:<id>`
     referencing an active run ID.

Chained commands (`&&`, `||`, `;`, `|`, newlines, `bash -c '...'`, `eval '...'`) are
parsed and checked per segment. External CLI lookups have a hard timeout and fail open
on infrastructure errors so a broken CLI never wedges an interactive session.

Pure Python standard library — zero external dependencies.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Callable

GUARDED_PREFIXES = tuple(
    p.strip() for p in os.environ.get("GUARD_BRANCH_PREFIXES", "gate/,pr/").split(",") if p.strip()
)
PROTECTED_BRANCHES = frozenset({"main", "master"})
IN_FLIGHT_STATUSES = frozenset({"queued", "in_progress", "waiting", "pending", "requested"})
SHELL_BINARIES = frozenset({"bash", "sh", "zsh", "dash"})
WRAPPER_BINARIES = frozenset({"sudo", "command", "exec", "nohup", "time", "builtin", "env"})
FIXES_RUN_RE = re.compile(r"fixes-run:(\d+)")
SEGMENT_SPLIT_RE = re.compile(r"\s*(?:&&|\|\||;|\||\n)\s*")
LOOKUP_TIMEOUT_SEC = 6

RunsLookup = Callable[[str], list[int] | None]
BranchLookup = Callable[[str], str | None]


def read_lead_session(path: Path | None) -> str | None:
    if path is None or not path.is_file():
        return None
    first = path.read_text(encoding="utf-8").splitlines()
    return first[0].strip() if first and first[0].strip() else None


def claim_lead_session(session_id: str, path: Path) -> bool:
    if not session_id.strip():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(session_id.strip() + "\n", encoding="utf-8")
    return True


def _run_cli(args: list[str], cwd: str | None = None) -> str | None:
    try:
        proc = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=LOOKUP_TIMEOUT_SEC,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None
    return proc.stdout if proc.returncode == 0 else None


def default_runs_in_flight(branch: str) -> list[int] | None:
    repo = os.environ.get("GUARD_GITHUB_REPO", "").strip()
    workflow = os.environ.get("GUARD_CI_WORKFLOW", "ci.yml").strip()
    if not repo:
        return None
    out = _run_cli([
        "gh", "run", "list", "-R", repo, "--workflow", workflow,
        "--branch", branch, "--json", "status,databaseId,event", "-L", "10",
    ])
    if out is None:
        return None
    try:
        rows = json.loads(out)
        return [
            int(r["databaseId"])
            for r in rows
            if r.get("status") in IN_FLIGHT_STATUSES and r.get("event", "pull_request") == "pull_request"
        ]
    except (ValueError, KeyError, TypeError):
        return None


def default_pr_branch(pr_number: str) -> str | None:
    repo = os.environ.get("GUARD_GITHUB_REPO", "").strip()
    if not repo:
        return None
    out = _run_cli(["gh", "pr", "view", pr_number, "-R", repo, "--json", "headRefName", "-q", ".headRefName"])
    return out.strip() or None if out else None


def default_git_branch(cwd: str) -> str | None:
    out = _run_cli(["git", "-C", cwd, "symbolic-ref", "--short", "-q", "HEAD"])
    return out.strip() or None if out else None


def _split_segments(command: str) -> list[str]:
    """Split a shell command string on top-level chain operators while respecting quotes."""
    segments: list[str] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    escape = False
    i = 0
    n = len(command)

    while i < n:
        ch = command[i]
        if escape:
            buf.append(ch)
            escape = False
            i += 1
            continue
        if ch == "\\" and not in_single:
            escape = True
            buf.append(ch)
            i += 1
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            buf.append(ch)
            i += 1
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            buf.append(ch)
            i += 1
            continue
        if not in_single and not in_double:
            two = command[i : i + 2]
            if two in ("&&", "||"):
                seg = "".join(buf).strip()
                if seg:
                    segments.append(seg)
                buf = []
                i += 2
                continue
            if ch in (";", "|", "\n"):
                seg = "".join(buf).strip()
                if seg:
                    segments.append(seg)
                buf = []
                i += 1
                continue
        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        segments.append(tail)
    return segments


def _strip_wrappers(tokens: list[str]) -> list[str]:
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if "=" in tok and not tok.startswith("-") and tok.split("=", 1)[0].isidentifier():
            idx += 1
            continue
        base = os.path.basename(tok)
        if base in WRAPPER_BINARIES:
            idx += 1
            continue
        break
    return tokens[idx:]


def _extract_git_push_targets(tokens: list[str], cwd: str, git_branch_fn: BranchLookup) -> tuple[bool, list[str]]:
    """Return (is_force, target_branches) for a `git ... push ...` command."""
    target_cwd = cwd
    i = 1
    while i < len(tokens) and tokens[i] != "push":
        if tokens[i] == "-C" and i + 1 < len(tokens):
            target_cwd = tokens[i + 1]
            i += 2
            continue
        i += 1
    if i >= len(tokens) or tokens[i] != "push":
        return (False, [])

    args = tokens[i + 1 :]
    is_force = False
    positionals: list[str] = []
    skip_next = False
    for a in args:
        if skip_next:
            skip_next = False
            continue
        if a in ("--dry-run", "-n", "--delete", "-d", "--tags"):
            return (False, [])
        if a in ("-f", "--force", "--force-with-lease") or a.startswith("--force-with-lease="):
            is_force = True
            continue
        if a in ("-o", "--push-option", "--repo", "--receive-pack"):
            skip_next = True
            continue
        if a.startswith("-"):
            continue
        positionals.append(a)

    # positionals[0] is remote; positionals[1:] are refspecs
    refspecs = positionals[1:]
    if not refspecs:
        branch = git_branch_fn(target_cwd)
        return (is_force, [branch] if branch else [])

    targets: list[str] = []
    for spec in refspecs:
        if spec.startswith(":"):
            continue  # branch deletion
        dst = spec.split(":", 1)[1] if ":" in spec else spec
        dst = dst.removeprefix("refs/heads/")
        if dst == "HEAD":
            branch = git_branch_fn(target_cwd)
            if branch:
                targets.append(branch)
        elif dst:
            targets.append(dst)
    return (is_force, targets)


def decide(
    command: str,
    *,
    session_id: str = "",
    lead_session: str | None = None,
    cwd: str = ".",
    runs_in_flight: RunsLookup = default_runs_in_flight,
    pr_branch: BranchLookup = default_pr_branch,
    git_branch: BranchLookup = default_git_branch,
    _depth: int = 0,
) -> tuple[bool, str]:
    """Return `(allowed, reason)` for a shell command string."""
    if _depth > 4 or not command.strip():
        return (True, "ok")

    fixes_ids = {int(m.group(1)) for m in FIXES_RUN_RE.finditer(command)}
    current_cwd = cwd

    for segment in _split_segments(command):
        try:
            tokens = shlex.split(segment)
        except ValueError:
            continue
        tokens = _strip_wrappers(tokens)
        if not tokens:
            continue

        cmd = os.path.basename(tokens[0])

        # Track cwd shifts inside chained commands
        if cmd == "cd" and len(tokens) >= 2:
            target = tokens[1]
            current_cwd = target if os.path.isabs(target) else os.path.normpath(os.path.join(current_cwd, target))
            continue

        # Recurse into `bash -c '...'` / `eval '...'`
        if cmd in SHELL_BINARIES and "-c" in tokens:
            c_idx = tokens.index("-c")
            if c_idx + 1 < len(tokens):
                ok, reason = decide(
                    tokens[c_idx + 1],
                    session_id=session_id,
                    lead_session=lead_session,
                    cwd=current_cwd,
                    runs_in_flight=runs_in_flight,
                    pr_branch=pr_branch,
                    git_branch=git_branch,
                    _depth=_depth + 1,
                )
                if not ok:
                    return (False, reason)
            continue

        if cmd == "eval" and len(tokens) >= 2:
            ok, reason = decide(
                " ".join(tokens[1:]),
                session_id=session_id,
                lead_session=lead_session,
                cwd=current_cwd,
                runs_in_flight=runs_in_flight,
                pr_branch=pr_branch,
                git_branch=git_branch,
                _depth=_depth + 1,
            )
            if not ok:
                return (False, reason)
            continue

        # Rule 1 & 2 & 3a: git push checks
        if cmd == "git" and "push" in tokens:
            is_force, targets = _extract_git_push_targets(tokens, current_cwd, git_branch)
            for branch in targets:
                if is_force and (branch in PROTECTED_BRANCHES or branch.startswith("release/")):
                    return (False, f"force-push to protected branch '{branch}' is forbidden")
                if branch in PROTECTED_BRANCHES and lead_session and session_id != lead_session:
                    return (False, f"push to '{branch}' restricted to active lead session '{lead_session}'")
                if any(branch.startswith(prefix) for prefix in GUARDED_PREFIXES):
                    active = runs_in_flight(branch) or []
                    if active and not (fixes_ids & set(active)):
                        return (
                            False,
                            f"CI run(s) {active} in flight on '{branch}'; wait or pass fixes-run:<id>",
                        )

        # Rule 1 & 3b: gh pr merge / ready / reopen
        if cmd == "gh" and len(tokens) >= 3 and tokens[1] == "pr":
            sub = tokens[2]
            if sub == "merge" and lead_session and session_id != lead_session:
                return (False, f"'gh pr merge' restricted to active lead session '{lead_session}'")
            if sub in ("ready", "reopen"):
                pr_arg = next((t for t in tokens[3:] if not t.startswith("-")), None)
                branch = pr_branch(pr_arg) if pr_arg else git_branch(current_cwd)
                if branch:
                    active = runs_in_flight(branch) or []
                    if active and not (fixes_ids & set(active)):
                        return (
                            False,
                            f"CI run(s) {active} in flight on '{branch}'; wait or pass fixes-run:<id>",
                        )

    return (True, "ok")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PreToolUse shell guard for multi-agent repos.")
    parser.add_argument("--hook", action="store_true", help="Emit Claude Code PreToolUse deny JSON on block")
    parser.add_argument("--claim-lead", metavar="SESSION_ID", help="Record active lead session lock")
    args = parser.parse_args(argv)

    lead_file_env = os.environ.get("GUARD_LEAD_SESSION_FILE", "").strip()
    lead_path = Path(lead_file_env) if lead_file_env else None

    if args.claim_lead:
        if lead_path is None:
            print("Set GUARD_LEAD_SESSION_FILE before claiming lead.", file=sys.stderr)
            return 2
        claim_lead_session(args.claim_lead, lead_path)
        print(f"Lead session set to {args.claim_lead}")
        return 0

    raw = sys.stdin.read().strip()
    if not raw:
        return 0
    try:
        payload = json.loads(raw)
        command = str(payload.get("tool_input", {}).get("command", ""))
        session_id = str(payload.get("session_id", ""))
    except Exception:
        return 0  # fail open on malformed hook payload

    lead_session = read_lead_session(lead_path)
    allowed, reason = decide(command, session_id=session_id, lead_session=lead_session, cwd=os.getcwd())

    if args.hook:
        if not allowed:
            deny = {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            }
            print(json.dumps(deny))
        return 0

    print(json.dumps({"allow": allowed, "reason": reason}))
    return 0 if allowed else 1


if __name__ == "__main__":
    raise SystemExit(main())
