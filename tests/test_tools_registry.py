"""Tests for the composable tools registry and individual tool plans."""
from __future__ import annotations

import pytest

from brown_agents.dtp.packet import build_task_packet
from brown_agents.tools import default_registry
from brown_agents.tools.osint import (
    AttackLookupTool,
    ShodanLookupTool,
    WhoisLookupTool,
)
from brown_agents.tools.validation import (
    NmapPlannerTool,
    SqlmapPlannerTool,
    ZapBaselineTool,
)


def test_default_registry_populates_all_categories():
    reg = default_registry()
    names = reg.names()
    # spot-check at least one from each category
    assert "whois_lookup" in names
    assert "nmap_planner" in names
    assert "scope_validate" in names
    assert "memory_query" in names


def test_describe_all_returns_safety_fields():
    reg = default_registry()
    for desc in reg.describe_all():
        assert desc["safety_class"] in ("passive", "active_dry_run", "active_authorized")
        assert "requires_scope" in desc


def test_passive_osint_tool_plan_includes_target():
    tool = WhoisLookupTool()
    packet = build_task_packet(
        kind="osint.enrich", title="t", description="d", requested_by="me"
    )
    plan = tool.plan({"target": "example.internal"}, packet)
    assert any("example.internal" in c for c in plan.commands)


def test_attack_lookup_default_technique():
    tool = AttackLookupTool()
    packet = build_task_packet(
        kind="osint.enrich", title="t", description="d", requested_by="me"
    )
    plan = tool.plan({}, packet)
    assert any("T1059.001" in c for c in plan.commands)


def test_shodan_lookup_is_passive_no_scope():
    tool = ShodanLookupTool()
    assert tool.safety_class == "passive"
    assert tool.requires_scope is False


def test_validation_tool_requires_scope_and_is_active_dry_run():
    nmap = NmapPlannerTool()
    assert nmap.safety_class == "active_dry_run"
    assert nmap.requires_scope is True


def test_nmap_plan_excludes_dangerous_nse_scripts():
    nmap = NmapPlannerTool()
    packet = build_task_packet(
        kind="validation.plan",
        title="t",
        description="d",
        requested_by="me",
        safety_profile="redteam-scoped",
    )
    plan = nmap.plan({"target": "10.42.0.10"}, packet)
    cmd = " ".join(plan.commands)
    for forbidden in ("--script=vuln", "exploit", "intrusive"):
        assert forbidden not in cmd or "Explicitly excluded" in " ".join(plan.safety_notes)


def test_sqlmap_planner_has_no_dump_or_exploit_flags():
    tool = SqlmapPlannerTool()
    packet = build_task_packet(
        kind="validation.plan",
        title="t",
        description="d",
        requested_by="me",
        safety_profile="redteam-scoped",
    )
    plan = tool.plan({"target": "https://lab.example.internal/login"}, packet)
    cmd = " ".join(plan.commands)
    # Detection only — these flags must NOT appear
    for forbidden in ("--dump", "--os-shell", "--os-pwn", "--sql-shell", "--passwords", "--tamper"):
        assert forbidden not in cmd
    # Risk/level capped at 1 + technique=B (boolean detection)
    assert "--risk=1" in cmd
    assert "--level=1" in cmd
    assert "--technique=B" in cmd


def test_zap_baseline_is_baseline_not_active():
    tool = ZapBaselineTool()
    packet = build_task_packet(
        kind="validation.plan",
        title="t",
        description="d",
        requested_by="me",
        safety_profile="redteam-scoped",
    )
    plan = tool.plan({"target": "https://lab.example.internal"}, packet)
    cmd = " ".join(plan.commands)
    assert "zap-baseline.py" in cmd
    # Full active scan tool would be `zap-full-scan.py` — we never use it
    assert "zap-full-scan" not in cmd


def test_registry_duplicate_register_rejected():
    reg = default_registry()
    with pytest.raises(ValueError):
        reg.register(WhoisLookupTool())


def test_by_category_filters_correctly():
    reg = default_registry()
    osint_tools = reg.by_category("osint")
    assert all(t.category == "osint" for t in osint_tools)
    assert len(osint_tools) >= 5
