"""Tests for SuiteAssessor and SuiteRunner."""
from __future__ import annotations

import pytest

from brown_agents.dtp.packet import build_task_packet
from brown_agents.management import (
    SuiteAssessor,
    SuiteRunner,
    available_operations,
    default_suites,
)


def test_three_operations_available():
    ops = available_operations()
    assert set(ops) == {"osint", "validation", "triage"}


def test_default_suites_match_operations():
    suites = default_suites()
    for op in available_operations():
        assert op in suites
        assert suites[op].operation == op


def test_assessor_returns_primary_and_alternatives():
    a = SuiteAssessor().assess("osint")
    assert a.primary.operation == "osint"
    assert len(a.alternatives) == 2
    alt_ops = {s.operation for s in a.alternatives}
    assert alt_ops == {"validation", "triage"}


def test_assessor_flags_redteam_scoped_for_validation():
    a = SuiteAssessor().assess("validation")
    assert a.primary.safety_profile == "redteam-scoped"
    assert any("REDTEAM-SCOPED" in n for n in a.notes)
    assert a.primary.default_execution_mode == "dry_run"


def test_assessor_rejects_unknown_operation():
    with pytest.raises(ValueError):
        SuiteAssessor().assess("not-a-thing")


def test_osint_suite_contains_expected_passive_tools():
    suite = default_suites()["osint"]
    expected_subset = {"whois_lookup", "shodan_lookup", "virustotal_lookup", "attack_lookup"}
    assert expected_subset.issubset(set(suite.tools))


def test_validation_suite_includes_scope_validator():
    suite = default_suites()["validation"]
    assert "scope_validate" in suite.tools


def test_suite_runner_runs_osint_offline(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.log"))
    monkeypatch.delenv("REDTEAM_SCOPE_FILE", raising=False)
    suite = default_suites()["osint"]
    packet = build_task_packet(
        kind="osint.enrich",
        title="t",
        description="d",
        requested_by="me",
        payload={"target": "example.internal"},
    )
    runner = SuiteRunner()
    result = runner.run(suite=suite, packet=packet, dry_run=True)
    assert result.refused is False
    # OSINT suite uses many tools; every tool should produce a ToolResult
    assert len(result.tool_results) >= 5
    # Audit log produced
    assert (tmp_path / "audit.log").exists()


def test_suite_runner_refuses_validation_without_scope(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.log"))
    monkeypatch.delenv("REDTEAM_SCOPE_FILE", raising=False)
    suite = default_suites()["validation"]
    packet = build_task_packet(
        kind="validation.plan",
        title="t",
        description="d",
        requested_by="me",
        technique_ids=["T1059.001"],
        target_keys=["cidr:10.42.0.0/16"],
        safety_profile="redteam-scoped",
        payload={"target": "10.42.0.0/24"},
    )
    runner = SuiteRunner()
    result = runner.run(suite=suite, packet=packet, dry_run=True)
    assert result.refused is True
    assert "REDTEAM_SCOPE_FILE" in (result.refusal_reason or "")
