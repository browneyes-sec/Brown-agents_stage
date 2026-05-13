"""Tests for the `brage` CLI."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cli import brage  # noqa: E402


def test_brage_version_emits_json(capsys):
    rc = brage.main(["version"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert "brown_agents" in out


def test_brage_agents_list(capsys):
    rc = brage.main(["agents", "list"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    for name in (
        "threat_hunter",
        "detection_engineer",
        "incident_triage",
        "report_writer",
        "memory_retriever",
    ):
        assert name in parsed


def test_brage_agents_suite_assess_osint(capsys):
    rc = brage.main(["agents", "suite", "assess", "--operation", "osint"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert parsed["operation"] == "osint"
    assert parsed["primary"]["safety_profile"] == "defensive"


def test_brage_agents_suite_assess_validation_notes_scope(capsys):
    rc = brage.main(["agents", "suite", "assess", "--operation", "validation"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert parsed["primary"]["safety_profile"] == "redteam-scoped"
    assert any("REDTEAM-SCOPED" in n for n in parsed["notes"])


def test_brage_tools_list(capsys):
    rc = brage.main(["tools", "list"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    names = {t["name"] for t in parsed}
    assert "whois_lookup" in names
    assert "nmap_planner" in names


def test_brage_tools_list_category_filter(capsys):
    rc = brage.main(["tools", "list", "--category", "osint"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert all(t["category"] == "osint" for t in parsed)


def test_brage_tools_plan_passive_tool(capsys):
    rc = brage.main(["tools", "plan", "whois_lookup", "--target", "example.internal"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert parsed["name"] == "whois_lookup"
    assert parsed["safety_class"] == "passive"
    assert any("example.internal" in c for c in parsed["plan"]["commands"])
    # DTP packet must be present and dry_run
    assert parsed["packet"]["safety"]["execution_mode"] == "dry_run"


def test_brage_tools_plan_active_tool_marks_scope(capsys):
    rc = brage.main(["tools", "plan", "nmap_planner", "--target", "10.42.0.0/24"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert parsed["safety_class"] == "active_dry_run"
    assert parsed["requires_scope"] is True
    assert parsed["packet"]["safety"]["safety_profile"] == "redteam-scoped"
    assert parsed["packet"]["safety"]["execution_mode"] == "dry_run"


def test_brage_mcp_manifest(capsys):
    rc = brage.main(["mcp", "manifest"])
    out = capsys.readouterr().out
    parsed = json.loads(out)
    assert rc == 0
    assert parsed["protocol"] == "mcp"
    assert "tools" in parsed
    assert "agents" in parsed


def test_brage_run_osint_dry_run_offline(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.log"))
    rc = brage.main(["run", "osint", "--task", '{"target":"example.internal"}', "--dry-run"])
    parsed = json.loads(capsys.readouterr().out)
    # OSINT suite uses memory_retriever — it should accept and not refuse.
    assert rc in (0, 2)
    assert parsed["refused"] is False
    assert parsed["packet"]["safety"]["execution_mode"] == "dry_run"
    assert len(parsed["tools"]) >= 5


def test_brage_run_validation_refuses_without_scope(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.log"))
    monkeypatch.delenv("REDTEAM_SCOPE_FILE", raising=False)
    rc = brage.main(
        [
            "run",
            "validation",
            "--task",
            '{"target":"10.42.0.0/24"}',
            "--technique",
            "T1059.001",
            "--target-key",
            "cidr:10.42.0.0/16",
            "--dry-run",
        ]
    )
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 3
    assert parsed["refused"] is True


def test_brage_run_unknown_target_reports_options(capsys):
    rc = brage.main(["run", "nonexistent_agent", "--task", "{}"])
    err = capsys.readouterr().err
    parsed = json.loads(err)
    assert rc == 1
    assert "agents" in parsed
    assert "suites" in parsed
