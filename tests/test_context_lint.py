from __future__ import annotations

import json
import shutil
from pathlib import Path

from tools.context_budget_report import measure_workspace
from tools.context_lint import lint_workspace

REPO_ROOT = Path(__file__).resolve().parents[1]


def _copy_workspace(dst: Path) -> Path:
    dst.mkdir(parents=True, exist_ok=True)
    for item in ("AGENTS.md", "CLAUDE.md", "desks", "rules", "state"):
        src = REPO_ROOT / item
        if src.is_dir():
            shutil.copytree(src, dst / item, ignore=shutil.ignore_patterns("._*", ".DS_Store"))
        else:
            shutil.copy2(src, dst / item)
    return dst


def test_template_workspace_passes_all_lint_checks():
    report = lint_workspace(REPO_ROOT)
    assert report.ok, f"Unexpected failures: {report.failures}"


def test_core_byte_cap_enforced(tmp_path: Path):
    ws = _copy_workspace(tmp_path / "ws")
    (ws / "CLAUDE.md").write_text("x" * 9000, encoding="utf-8")
    report = lint_workspace(ws)
    assert not report.ok
    assert any(f.check == "cap:core" for f in report.failures)


def test_forbidden_override_drift_word_caught_outside_backticks(tmp_path: Path):
    ws = _copy_workspace(tmp_path / "ws")
    # Allowed inside inline backticks (documentation/examples), forbidden in live rules
    (ws / "rules" / "budget.md").write_text(
        "# Budget\n\nThis section supersedes the October cap.\n", encoding="utf-8"
    )
    report = lint_workspace(ws)
    assert not report.ok
    assert any(f.check == "drift-words" and f.target == "budget.md" for f in report.failures)


def test_silent_at_import_blocked_outside_code_spans(tmp_path: Path):
    ws = _copy_workspace(tmp_path / "ws")
    (ws / "CLAUDE.md").write_text("# Core\n\n@rules/release.md\n", encoding="utf-8")
    report = lint_workspace(ws)
    assert not report.ok
    assert any(f.check == "no-imports" and f.target == "CLAUDE.md" for f in report.failures)


def test_desk_overlay_missing_topic_fails(tmp_path: Path):
    ws = _copy_workspace(tmp_path / "ws")
    overlay = ws / "desks" / "reviewer" / "overlay.json"
    data = json.loads(overlay.read_text(encoding="utf-8"))
    data["required_topics"] = ["rules/does-not-exist.md"]
    overlay.write_text(json.dumps(data), encoding="utf-8")
    report = lint_workspace(ws)
    assert not report.ok
    assert any(f.check == "overlay-ref" for f in report.failures)


def test_state_now_line_cap_enforced(tmp_path: Path):
    ws = _copy_workspace(tmp_path / "ws")
    (ws / "state" / "NOW.md").write_text("\n".join(f"line {i}" for i in range(20)), encoding="utf-8")
    report = lint_workspace(ws)
    assert not report.ok
    assert any(f.check == "cap:state" for f in report.failures)


def test_context_budget_report_demonstrates_savings():
    stats = measure_workspace(REPO_ROOT)
    assert stats["monolith_equivalent_bytes"] > 0
    for role in ("lead", "worker", "reviewer"):
        assert stats["roles"][role]["startup_savings_vs_monolith_pct"] > 30.0
