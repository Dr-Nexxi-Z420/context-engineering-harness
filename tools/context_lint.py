#!/usr/bin/env python3
"""Context budget and rule hygiene linter for split-context agent workspaces.

Checks:
  1. Hard line & byte caps per context tier:
     - AGENTS.md pointer:  <= 10 lines / 1,024 bytes
     - CLAUDE.md core:     <= 80 lines / 8,192 bytes
     - desks/<role>/CLAUDE.md: per overlay.json (default <= 60 lines / 5,120 bytes)
     - rules/*.md topics:  <= 120 lines / 8,192 bytes
     - state/NOW.md:       <= 15 lines / 1,536 bytes
  2. No override-drift wording (supersedes|replaces|lifts|suspended) in live rule files.
  3. No silent `@import` directives outside inline backtick spans.
  4. Valid `overlay.json` schema and existing `required_topics` references per desk.

Record files (`CHANGELOG.md`, `CONTRADICTIONS.md`, `MAP.md`) are exempt from
caps and override-word checks because they are never loaded into agent startup context.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

RECORD_FILES = frozenset({"CHANGELOG.md", "CONTRADICTIONS.md", "MAP.md"})
DRIFT_WORDS_RE = re.compile(r"\b(supersed\w*|replaces?|lifts?|suspended)\b", re.IGNORECASE)
IMPORT_RE = re.compile(r"(?:^|\s)@[A-Za-z0-9_./~-]+")
BACKTICK_SPAN_RE = re.compile(r"`[^`]*`")
FENCED_BLOCK_RE = re.compile(r"```.*?```", re.DOTALL)

REQUIRED_OVERLAY_KEYS = frozenset({
    "role",
    "tier",
    "recommended_model_tier",
    "can_merge_main",
    "can_edit_rules",
    "required_topics",
    "max_lines",
    "max_bytes",
})


@dataclass(frozen=True)
class CheckResult:
    status: str  # PASS | FAIL | SKIP
    check: str
    target: str
    detail: str


@dataclass
class LintReport:
    results: list[CheckResult] = field(default_factory=list)

    def add(self, status: str, check: str, target: str, detail: str) -> None:
        self.results.append(CheckResult(status=status, check=check, target=target, detail=detail))

    @property
    def failures(self) -> list[CheckResult]:
        return [r for r in self.results if r.status == "FAIL"]

    @property
    def ok(self) -> bool:
        return len(self.failures) == 0


def _strip_code_spans(text: str) -> str:
    without_fences = FENCED_BLOCK_RE.sub("", text)
    return BACKTICK_SPAN_RE.sub("", without_fences)


def check_cap(report: LintReport, label: str, path: Path, max_lines: int, max_bytes: int) -> None:
    rel = path.name
    if not path.is_file():
        report.add("FAIL", f"cap:{label}", str(path), "missing required file")
        return
    raw = path.read_bytes()
    lines = raw.decode("utf-8").splitlines()
    n_lines, n_bytes = len(lines), len(raw)
    if n_lines > max_lines or n_bytes > max_bytes:
        report.add(
            "FAIL",
            f"cap:{label}",
            rel,
            f"{n_lines} lines / {n_bytes} B exceeds cap ({max_lines} lines / {max_bytes} B)",
        )
    else:
        report.add("PASS", f"cap:{label}", rel, f"{n_lines}/{max_lines} lines, {n_bytes}/{max_bytes} B")


def check_drift_words(report: LintReport, path: Path) -> None:
    text = _strip_code_spans(path.read_text(encoding="utf-8"))
    hits: list[str] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        match = DRIFT_WORDS_RE.search(line)
        if match:
            hits.append(f"L{lineno}:{match.group(0)}")
    if hits:
        report.add("FAIL", "drift-words", path.name, f"forbidden override wording: {', '.join(hits[:5])}")
    else:
        report.add("PASS", "drift-words", path.name, "clean")


def check_imports(report: LintReport, path: Path) -> None:
    text = _strip_code_spans(path.read_text(encoding="utf-8"))
    hits: list[str] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        match = IMPORT_RE.search(line)
        if match:
            hits.append(f"L{lineno}:{match.group(0).strip()}")
    if hits:
        report.add("FAIL", "no-imports", path.name, f"silent @import directive: {', '.join(hits[:5])}")
    else:
        report.add("PASS", "no-imports", path.name, "clean")


def check_desk_overlay(report: LintReport, root: Path, desk_dir: Path) -> tuple[int, int]:
    overlay_path = desk_dir / "overlay.json"
    default_caps = (60, 5120)
    if not overlay_path.is_file():
        report.add("FAIL", "overlay", str(desk_dir.name), "missing overlay.json")
        return default_caps
    try:
        data = json.loads(overlay_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        report.add("FAIL", "overlay", str(desk_dir.name), f"invalid JSON: {exc}")
        return default_caps

    missing = sorted(REQUIRED_OVERLAY_KEYS - set(data))
    if missing:
        report.add("FAIL", "overlay", str(desk_dir.name), f"missing keys: {', '.join(missing)}")
        return default_caps

    if data["role"] != desk_dir.name:
        report.add("FAIL", "overlay", str(desk_dir.name), f"role mismatch: {data['role']!r} != {desk_dir.name!r}")
        return default_caps

    for topic in data["required_topics"]:
        if not (root / topic).is_file():
            report.add("FAIL", "overlay-ref", str(desk_dir.name), f"missing required topic: {topic}")
            return (int(data["max_lines"]), int(data["max_bytes"]))

    report.add("PASS", "overlay", str(desk_dir.name), f"tier={data['tier']}, topics={len(data['required_topics'])}")
    return (int(data["max_lines"]), int(data["max_bytes"]))


def lint_workspace(root: Path) -> LintReport:
    report = LintReport()

    # 1. Core and pointer
    pointer = root / "AGENTS.md"
    check_cap(report, "pointer", pointer, max_lines=10, max_bytes=1024)
    if pointer.is_file():
        check_drift_words(report, pointer)
        check_imports(report, pointer)

    core = root / "CLAUDE.md"
    check_cap(report, "core", core, max_lines=80, max_bytes=8192)
    if core.is_file():
        check_drift_words(report, core)
        check_imports(report, core)

    # 2. Role desks
    desks_dir = root / "desks"
    if not desks_dir.is_dir():
        report.add("FAIL", "desks", "desks/", "missing desks directory")
    else:
        desk_dirs = sorted(d for d in desks_dir.iterdir() if d.is_dir() and not d.name.startswith("."))
        if not desk_dirs:
            report.add("FAIL", "desks", "desks/", "no role desks found")
        for desk in desk_dirs:
            max_lines, max_bytes = check_desk_overlay(report, root, desk)
            desk_doc = desk / "CLAUDE.md"
            check_cap(report, f"desk:{desk.name}", desk_doc, max_lines=max_lines, max_bytes=max_bytes)
            if desk_doc.is_file():
                check_drift_words(report, desk_doc)
                check_imports(report, desk_doc)

    # 3. Topic rules
    rules_dir = root / "rules"
    if not rules_dir.is_dir():
        report.add("FAIL", "rules", "rules/", "missing rules directory")
    else:
        for md in sorted(p for p in rules_dir.glob("*.md") if not p.name.startswith("._")):
            if md.name in RECORD_FILES:
                report.add("SKIP", "record", md.name, "audit record file (exempt from startup caps)")
                check_imports(report, md)
                continue
            check_cap(report, f"topic:{md.stem}", md, max_lines=120, max_bytes=8192)
            check_drift_words(report, md)
            check_imports(report, md)

    # 4. Externalized live state
    state_now = root / "state" / "NOW.md"
    check_cap(report, "state", state_now, max_lines=15, max_bytes=1536)
    if state_now.is_file():
        check_imports(report, state_now)

    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lint split-context budgets and rule hygiene.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Workspace root directory (default: repo root)",
    )
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON summary")
    args = parser.parse_args(argv)

    report = lint_workspace(args.root.resolve())
    if args.as_json:
        payload = {
            "ok": report.ok,
            "failures": len(report.failures),
            "checks": [r.__dict__ for r in report.results],
        }
        print(json.dumps(payload, indent=2))
    else:
        for r in report.results:
            print(f"{r.status:<4} {r.check:<18} {r.target:<22} {r.detail}")
        print(f"RESULT {'PASS' if report.ok else f'FAIL ({len(report.failures)})'}")
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
