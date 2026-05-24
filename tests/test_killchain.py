"""Tests for the Cyber Kill Chain engine."""
from __future__ import annotations

import pytest

from brown_agents.killchain import CKC_PHASES, list_phases, map_operation, plan_for


def test_eight_phases_present_in_order():
    ids = [p.phase for p in CKC_PHASES]
    assert ids == [
        "reconnaissance",
        "weaponization",
        "delivery",
        "exploitation",
        "installation",
        "command_and_control",
        "actions_on_objectives",
        "monetization",
    ]
    assert [p.order for p in CKC_PHASES] == list(range(1, 9))


def test_lockheed_versus_microsoft_source_attribution():
    sources = {p.phase: p.source for p in CKC_PHASES}
    # First 7 phases come from Lockheed; Microsoft adds Monetization.
    assert sources["reconnaissance"] == "lockheed"
    assert sources["actions_on_objectives"] == "lockheed"
    assert sources["monetization"] == "microsoft"
    lockheed_count = sum(1 for p in CKC_PHASES if p.source == "lockheed")
    microsoft_count = sum(1 for p in CKC_PHASES if p.source == "microsoft")
    assert lockheed_count == 7
    assert microsoft_count == 1


def test_list_phases_returns_dicts():
    rows = list_phases()
    assert len(rows) == 8
    for row in rows:
        assert {"phase", "title", "defensive_intent", "safety_class"}.issubset(row.keys())


def test_plan_for_single_phase_includes_blocked_actions_and_references():
    plan = plan_for(phase="weaponization", target="lab.example.internal")
    assert plan["phase_count"] == 1
    p = plan["phases"][0]
    assert p["phase"] == "weaponization"
    blocked_joined = "\n".join(plan["blocked_actions"])
    assert "automated malware" in blocked_joined or "payload generation" in blocked_joined
    assert any("lockheedmartin" in r for r in plan["references"])


def test_plan_for_all_returns_eight_phases_and_microsoft_ref():
    plan = plan_for(phase="all", target="lab.example.internal")
    assert plan["phase_count"] == 8
    refs = "\n".join(plan["references"])
    assert "microsoft" in refs.lower()
    assert "lockheedmartin" in refs.lower()


def test_plan_for_unknown_phase_raises():
    with pytest.raises(ValueError):
        plan_for(phase="not-a-phase", target="x")


def test_destructive_ttps_in_blocked_actions_for_actions_on_objectives():
    plan = plan_for(phase="actions_on_objectives", target="lab")
    blocked = "\n".join(plan["phases"][0]["blocked_actions"])
    for tid in ("T1486", "T1485", "T1561", "T1565", "T1491", "T1490"):
        assert tid in blocked


def test_map_operation_purple_covers_first_seven_phases():
    mapping = map_operation("purple")
    phases = [p["phase"] for p in mapping["phases"]]
    assert len(phases) == 7
    assert "monetization" not in phases


def test_map_operation_unknown_raises():
    with pytest.raises(ValueError):
        map_operation("not-an-op")


def test_active_phases_require_approval():
    # Reconnaissance is safe / no approval; weaponization+ require it.
    safe = next(p for p in CKC_PHASES if p.phase == "reconnaissance")
    sim = next(p for p in CKC_PHASES if p.phase == "weaponization")
    assert safe.requires_approval is False
    assert sim.requires_approval is True
