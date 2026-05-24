"""Tests for the new brage CLI surfaces: skills, ckc, workflows, notify, reports."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cli import brage  # noqa: E402


def test_brage_skills_list(capsys):
    rc = brage.main(["skills", "list"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    names = {s["name"] for s in parsed}
    for expected in (
        "report.pdf.audit",
        "notify.email",
        "schedule.cron",
        "purple.exercise",
        "ckc.plan",
    ):
        assert expected in names


def test_brage_skills_list_category_filter(capsys):
    rc = brage.main(["skills", "list", "--category", "killchain"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert all(r["category"] == "killchain" for r in parsed)


def test_brage_skills_list_capability_filter(capsys):
    rc = brage.main(["skills", "list", "--capability", "notify.email"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert any(r["name"] == "notify.email" for r in parsed)


def test_brage_skills_validate_reports_missing_input(capsys):
    rc = brage.main(["skills", "validate", "report.pdf.audit"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 2
    assert parsed["valid"] is False
    assert parsed["errors"]


def test_brage_skills_run_passes_through_plan(capsys):
    rc = brage.main(
        [
            "skills",
            "run",
            "report.pdf.audit",
            "--param",
            "title=Q2",
            "--param",
            "audience=audit",
            "--param",
            "case_id=C-001",
        ]
    )
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert parsed["result"]["status"] == "ok"
    assert parsed["packet"]["kind"] == "skill.invoke"
    assert parsed["packet"]["safety"]["execution_mode"] == "dry_run"


def test_brage_skills_run_with_approve_refuses(capsys):
    rc = brage.main(
        [
            "skills",
            "run",
            "report.pdf.audit",
            "--param",
            "title=Q2",
            "--param",
            "audience=audit",
            "--param",
            "case_id=C-001",
            "--approve",
        ]
    )
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 3
    assert parsed["result"]["status"] == "refused"


def test_brage_skills_compose_emits_combined_plan(capsys):
    rc = brage.main(
        [
            "skills",
            "compose",
            "ckc.plan",
            "report.pdf.audit",
            "--param",
            "ckc.plan:phase=reconnaissance",
            "--param",
            "ckc.plan:target=lab.example.internal",
            "--param",
            "report.pdf.audit:title=X",
            "--param",
            "report.pdf.audit:audience=audit",
            "--param",
            "report.pdf.audit:case_id=C-001",
        ]
    )
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert parsed["plan"]["steps"]


def test_brage_ckc_phases_lists_eight(capsys):
    rc = brage.main(["ckc", "phases"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert len(parsed) == 8


def test_brage_ckc_plan_single_phase(capsys):
    rc = brage.main(
        ["ckc", "plan", "--phase", "reconnaissance", "--target", "lab.example.internal"]
    )
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert parsed["plan"]["phase_count"] == 1
    assert parsed["packet"]["kind"] == "ckc.plan"


def test_brage_ckc_plan_all(capsys):
    rc = brage.main(["ckc", "plan", "--phase", "all", "--target", "lab.example.internal"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert parsed["plan"]["phase_count"] == 8


def test_brage_ckc_map_purple(capsys):
    rc = brage.main(["ckc", "map", "--operation", "purple"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert parsed["operation"] == "purple"
    assert len(parsed["phases"]) == 7


def test_brage_workflows_schedule_dry_run(capsys):
    rc = brage.main(
        ["workflows", "schedule", "--agent", "triage", "--cron", "0 6 * * *"]
    )
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert parsed["packet"]["kind"] == "schedule.plan"
    assert parsed["packet"]["safety"]["execution_mode"] == "dry_run"


def test_brage_notify_email_dry_run_no_delivery(capsys):
    rc = brage.main(
        [
            "notify",
            "email",
            "--to",
            "ops@example.internal",
            "--subject",
            "ping",
            "--body",
            "please review",
        ]
    )
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert parsed["packet"]["kind"] == "notify.plan"
    # never auto-send: blocked_actions surface this
    blocked = parsed["result"]["plan"]["blocked_actions"]
    assert any("send email automatically" in b for b in blocked)


def test_brage_reports_audit_dry_run(capsys):
    rc = brage.main(
        [
            "reports",
            "audit",
            "--format",
            "pdf",
            "--title",
            "Q2",
            "--audience",
            "audit",
            "--case",
            "C-001",
        ]
    )
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert parsed["packet"]["kind"] == "audit.blueprint"


def test_brage_agents_list_includes_new_agents(capsys):
    rc = brage.main(["agents", "list"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    for name in (
        "purple_operator",
        "adversary_emulator",
        "kill_chain_analyst",
        "audit_writer",
        "notification_coordinator",
        "workflow_scheduler",
        "reassessment_planner",
        "retake_planner",
    ):
        assert name in parsed


def test_brage_agents_suite_assess_purple_is_redteam_scoped(capsys):
    rc = brage.main(["agents", "suite", "assess", "--operation", "purple"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert parsed["primary"]["safety_profile"] == "redteam-scoped"
    assert parsed["primary"]["default_execution_mode"] == "dry_run"


def test_brage_agents_suite_assess_ckc_is_defensive(capsys):
    rc = brage.main(["agents", "suite", "assess", "--operation", "ckc"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert parsed["primary"]["safety_profile"] == "defensive"


def test_brage_agents_suite_assess_audit_is_defensive(capsys):
    rc = brage.main(["agents", "suite", "assess", "--operation", "audit"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert parsed["primary"]["safety_profile"] == "defensive"
