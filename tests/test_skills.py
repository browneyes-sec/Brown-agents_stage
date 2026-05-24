"""Tests for the Vercel-style skills layer."""
from __future__ import annotations

import pytest

from brown_agents.skills import default_skill_registry
from brown_agents.skills.base import SkillPlan, SkillResult


def test_default_registry_contains_expected_skills():
    reg = default_skill_registry()
    expected = {
        "report.pdf.audit",
        "notify.email",
        "schedule.cron",
        "assessment.reassess",
        "assessment.retake",
        "purple.exercise",
        "ckc.plan",
        "memory.audit",
    }
    assert expected.issubset(set(reg.names()))


def test_each_skill_has_manifest_and_dry_run_plan():
    reg = default_skill_registry()
    for skill in reg:
        m = skill.manifest()
        assert m.name == skill.name
        assert m.version
        assert m.category
        assert m.safety_profile in {"defensive", "redteam-scoped"}
        plan = skill.plan(_default_params(skill.name), None)
        assert isinstance(plan, SkillPlan)
        assert plan.skill == skill.name
        assert plan.steps, f"skill {skill.name} produced empty plan"


def test_notify_email_blocks_wildcards():
    reg = default_skill_registry()
    skill = reg.get("notify.email")
    plan = skill.plan({"to": "*@example.invalid", "subject": "s", "body": "b"}, None)
    # The wildcard recipient must be dropped, the plan must surface the rejection.
    assert any("Reject" in s.title or "drop" in s.action for s in plan.steps)


def test_notify_email_blocks_actions_list_includes_auto_send():
    reg = default_skill_registry()
    skill = reg.get("notify.email")
    plan = skill.plan({"to": "ok@example.internal", "subject": "s", "body": "b"}, None)
    assert any("send email automatically" in b for b in plan.blocked_actions)


def test_schedule_cron_rejects_invalid_expression():
    reg = default_skill_registry()
    skill = reg.get("schedule.cron")
    plan = skill.plan({"agent": "triage", "cron": "not-a-cron"}, None)
    assert any("invalid cron expression" in b for b in plan.blocked_actions)


def test_schedule_cron_accepts_valid_expression():
    reg = default_skill_registry()
    skill = reg.get("schedule.cron")
    plan = skill.plan({"agent": "triage", "cron": "0 6 * * *"}, None)
    assert plan.blocked_actions == [] or all("invalid" not in b for b in plan.blocked_actions)


def test_purple_exercise_lists_blocked_offensive_actions():
    reg = default_skill_registry()
    skill = reg.get("purple.exercise")
    plan = skill.plan({"technique_ids": "T1059.001", "scope": "config/scope.example.yaml"}, None)
    blocked = "\n".join(plan.blocked_actions)
    for needle in (
        "weaponized payload",
        "credential dumping",
        "lateral movement",
        "persistence",
        "real C2",
        "data exfiltration",
        "destructive impact",
    ):
        assert needle in blocked


def test_ckc_plan_skill_includes_8_phases_for_all():
    reg = default_skill_registry()
    skill = reg.get("ckc.plan")
    plan = skill.plan({"phase": "all", "target": "lab.example.internal"}, None)
    assert len(plan.steps) == 8


def test_validate_reports_missing_input():
    reg = default_skill_registry()
    skill = reg.get("report.pdf.audit")
    errors = skill.validate({})
    assert errors  # title/audience/case_id all required by manifest


def test_invoke_returns_ok_for_valid_input():
    reg = default_skill_registry()
    skill = reg.get("report.pdf.audit")
    result = skill.invoke(
        {"title": "Q2", "audience": "audit", "case_id": "C-001"},
        None,
        approve=False,
    )
    assert isinstance(result, SkillResult)
    assert result.status == "ok"
    assert result.plan is not None


def test_invoke_refuses_when_approve_without_operator_gate():
    reg = default_skill_registry()
    skill = reg.get("report.pdf.audit")
    result = skill.invoke(
        {"title": "Q2", "audience": "audit", "case_id": "C-001"},
        None,
        approve=True,
    )
    assert result.status == "refused"
    assert "two-person" in (result.reason or "")


def test_compose_inherits_blocked_actions_and_gates():
    reg = default_skill_registry()
    plan = reg.compose(
        ["ckc.plan", "report.pdf.audit"],
        params={
            "ckc.plan": {"phase": "reconnaissance", "target": "lab.example.internal"},
            "report.pdf.audit": {"title": "X", "audience": "audit", "case_id": "C-001"},
        },
    )
    assert plan.steps  # composed list of steps
    assert plan.approval_gates  # at least one gate carried over


def test_registry_register_duplicate_raises():
    reg = default_skill_registry()
    any_skill = next(iter(reg))
    with pytest.raises(ValueError):
        reg.register(any_skill)


def _default_params(name: str) -> dict:
    defaults = {
        "report.pdf.audit": {"title": "t", "audience": "audit", "case_id": "C-001"},
        "notify.email": {"to": "ok@example.internal", "subject": "s", "body": "b"},
        "schedule.cron": {"agent": "triage", "cron": "0 6 * * *"},
        "assessment.reassess": {"system": "crm", "case_id": "C-001"},
        "assessment.retake": {"service": "crm", "controls": "AC-2,AU-2"},
        "purple.exercise": {"technique_ids": "T1059.001", "scope": "config/scope.example.yaml"},
        "ckc.plan": {"phase": "reconnaissance", "target": "lab.example.internal"},
        "memory.audit": {"collection": "all"},
    }
    return defaults.get(name, {})
