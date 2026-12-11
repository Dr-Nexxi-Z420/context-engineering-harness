#!/usr/bin/env python3
"""Measure exact startup context footprint (bytes & estimated tokens) per agent role.

Demonstrates the signal-to-noise savings of split-context architecture vs. loading
every role instruction and topic module unconditionally on every turn.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

RECORD_FILES = frozenset({"CHANGELOG.md", "CONTRADICTIONS.md", "MAP.md"})


def approx_tokens(num_bytes: int) -> int:
    """Conservative ~3.8 bytes/token estimate for English + Markdown."""
    return math.ceil(num_bytes / 3.8)


def measure_workspace(root: Path) -> dict:
    core_bytes = (root / "CLAUDE.md").stat().st_size
    state_bytes = (root / "state" / "NOW.md").stat().st_size

    topic_files = [
        p
        for p in sorted((root / "rules").glob("*.md"))
        if p.name not in RECORD_FILES and not p.name.startswith("._")
    ]
    all_topics_bytes = sum(p.stat().st_size for p in topic_files)

    desk_dirs = sorted(d for d in (root / "desks").iterdir() if d.is_dir() and not d.name.startswith("."))
    all_desks_bytes = sum((d / "CLAUDE.md").stat().st_size for d in desk_dirs)

    monolith_bytes = core_bytes + state_bytes + all_desks_bytes + all_topics_bytes
    monolith_tokens = approx_tokens(monolith_bytes)

    roles: dict[str, dict] = {}
    for desk in desk_dirs:
        overlay = json.loads((desk / "overlay.json").read_text(encoding="utf-8"))
        desk_bytes = (desk / "CLAUDE.md").stat().st_size
        startup_bytes = core_bytes + desk_bytes + state_bytes
        required_topic_bytes = sum((root / t).stat().st_size for t in overlay.get("required_topics", []))
        startup_tokens = approx_tokens(startup_bytes)
        savings_pct = round((1 - startup_bytes / monolith_bytes) * 100, 1) if monolith_bytes else 0.0
        roles[desk.name] = {
            "startup_bytes": startup_bytes,
            "startup_tokens_est": startup_tokens,
            "with_required_topics_bytes": startup_bytes + required_topic_bytes,
            "with_required_topics_tokens_est": approx_tokens(startup_bytes + required_topic_bytes),
            "startup_savings_vs_monolith_pct": savings_pct,
        }

    return {
        "monolith_equivalent_bytes": monolith_bytes,
        "monolith_equivalent_tokens_est": monolith_tokens,
        "roles": roles,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Report per-role startup context budgets.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    data = measure_workspace(args.root.resolve())
    if args.as_json:
        print(json.dumps(data, indent=2))
        return 0

    print(
        f"Monolithic baseline (all rules + all desks + state): "
        f"{data['monolith_equivalent_bytes']} B (~{data['monolith_equivalent_tokens_est']} tokens)"
    )
    print("-" * 76)
    print(f"{'Role':<12} {'Startup (B)':>12} {'Est. Tokens':>12} {'Savings':>10} {'+ Req Topics':>16}")
    for role, stats in data["roles"].items():
        print(
            f"{role:<12} {stats['startup_bytes']:>12} {stats['startup_tokens_est']:>12} "
            f"{stats['startup_savings_vs_monolith_pct']:>9.1f}% "
            f"{stats['with_required_topics_tokens_est']:>11} tok"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
