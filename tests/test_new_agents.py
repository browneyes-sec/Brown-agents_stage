"""Tests for the purple / CKC / audit / scheduler / reassessment / retake / notify agents."""
from __future__ import annotations

from brown_agents.agents import (
    AGENT_REGISTRY,
    AdversaryEmulator,
    AuditWriter,
    KillChainAnalyst,
    NotificationCoordinator,
    PurpleOperator,
    ReassessmentPlanner,
    RetakePlanner,
    WorkflowScheduler,
)
from brown_agents.agents.base import AgentTask, ContextPacket


def _packet(payload: dict, *, technique_ids: list[str] | None = None) -> ContextPacket:
    return ContextPacket(
        task=AgentTask(
            kind="test",
            payload=payload,
            case_id="C-001",
            requested_by="tester",
            technique_ids=list(technique_ids or []),
        ),
        env="dev",
        tenant="default",
    )


def _fixture_agent(cls):
    # Bypass the BaseAgent constructor's memory/audit injections for unit tests.
    obj = cls.__new__(cls)
    obj.memory = None  # type: ignore[attr-defined]
    obj.audit = _DummyAudit()
    obj.llm_router = None  # type: ignore[attr-defined]
    return obj


class _DummyAudit:
    def emit_simple(self, *a, **kw):
        pass


def test_registry_includes_all_new_agents():
    expected = {
        "purple_operator",
        "adversary_emulator",
        "kill_chain_analyst",
        "audit_writer",
        "notification_coordinator",
        "workflow_scheduler",
        "reassessment_planner",
        "retake_planner",
    }
    assert expected.issubset(set(AGENT_REGISTRY.keys()))


def test_purple_operator_requires_technique_ids():
    agent = _fixture_agent(PurpleOperator)
    result = agent.run(_packet({}))
    assert result.status == "refused"


def test_purple_operator_pairs_detection_for_each_ttp():
    agent = _fixture_agent(PurpleOperator)
    result = agent.run(_packet({}, technique_ids=["T1059.001", "T1204"]))
    assert result.status == "ok"
    exercises = result.output["exercises"]
    assert len(exercises) == 2
    for e in exercises:
        assert e["detection_pairing"]["agent"] == "detection_engineer"
        assert "weaponized payload" in " ".join(e["blocked"]).lower()


def test_adversary_emulator_refuses_always_blocked_ttps():
    agent = _fixture_agent(AdversaryEmulator)
    # T1486 is in ALWAYS_BLOCKED_TTPS.
    result = agent.run(_packet({}, technique_ids=["T1486"]))
    assert result.status == "refused"
    assert "always blocked" in (result.reason or "").lower()


def test_adversary_emulator_emits_blocked_capabilities_for_safe_ttp():
    agent = _fixture_agent(AdversaryEmulator)
    result = agent.run(_packet({}, technique_ids=["T1059.001"]))
    assert result.status == "ok"
    blocked = " ".join(result.output["blocked_capabilities"]).lower()
    for needle in (
        "weaponized payload",
        "credential dumping",
        "lateral movement",
        "persistence",
        "real c2",
        "evasion",
    ):
        assert needle in blocked


def test_kill_chain_analyst_returns_8_phases_for_all():
    agent = _fixture_agent(KillChainAnalyst)
    result = agent.run(_packet({"phase": "all", "target": "lab"}))
    assert result.status == "ok"
    assert result.output["phase_count"] == 8


def test_kill_chain_analyst_returns_operation_mapping_when_requested():
    agent = _fixture_agent(KillChainAnalyst)
    result = agent.run(_packet({"phase": "reconnaissance", "target": "lab", "operation": "osint"}))
    assert result.status == "ok"
    assert result.output["operation_mapping"]["operation"] == "osint"


def test_audit_writer_emits_blueprint_with_ckc_section():
    agent = _fixture_agent(AuditWriter)
    result = agent.run(_packet({"title": "Q2", "audience": "audit"}))
    assert result.status == "ok"
    sec_ids = [s["id"] for s in result.output["audit_blueprint"]["sections"]]
    assert "ckc-mapping" in sec_ids


def test_notification_coordinator_refuses_wildcard_recipients():
    agent = _fixture_agent(NotificationCoordinator)
    result = agent.run(_packet({"to": "*@example.invalid", "subject": "s"}))
    assert result.status == "refused"


def test_notification_coordinator_accepts_explicit_recipients():
    agent = _fixture_agent(NotificationCoordinator)
    result = agent.run(_packet({"to": "ops@example.internal", "subject": "s", "body": "b"}))
    assert result.status == "ok"
    assert "auto-send" in result.output["blocked_actions"]


def test_workflow_scheduler_rejects_invalid_cron():
    agent = _fixture_agent(WorkflowScheduler)
    result = agent.run(_packet({"agent": "triage", "cron": "not-a-cron"}))
    assert result.status == "refused"


def test_workflow_scheduler_emits_dry_run_descriptor():
    agent = _fixture_agent(WorkflowScheduler)
    result = agent.run(_packet({"agent": "triage", "cron": "0 6 * * *"}))
    assert result.status == "ok"
    assert result.output["descriptor"]["dry_run"] is True
    assert "operator" in result.output["descriptor"]["install_hint"].lower()


def test_reassessment_planner_rejects_short_cadence():
    agent = _fixture_agent(ReassessmentPlanner)
    result = agent.run(_packet({"system": "crm", "cadence_days": 1}))
    assert result.status == "refused"


def test_reassessment_planner_emits_steps():
    agent = _fixture_agent(ReassessmentPlanner)
    result = agent.run(_packet({"system": "crm", "cadence_days": 90}))
    assert result.status == "ok"
    steps = [s["step"] for s in result.output["reassessment_plan"]["steps"]]
    assert "scope-revalidate" in steps
    assert "memory-diff" in steps


def test_retake_planner_requires_controls_list():
    agent = _fixture_agent(RetakePlanner)
    result = agent.run(_packet({"service": "crm"}))
    assert result.status == "refused"


def test_retake_planner_emits_retest_per_control():
    agent = _fixture_agent(RetakePlanner)
    result = agent.run(_packet({"service": "crm", "controls": ["AC-2", "AU-2"]}))
    assert result.status == "ok"
    retests = result.output["retake_plan"]["retests"]
    assert {r["control"] for r in retests} == {"AC-2", "AU-2"}
