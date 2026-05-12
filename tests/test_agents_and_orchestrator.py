from __future__ import annotations

from pathlib import Path

from brown_agents.agents import AGENT_REGISTRY
from brown_agents.governance.audit import AuditLog
from brown_agents.memory.chroma_client import ChromaMemoryClient
from brown_agents.orchestrator.openclaw_adapter import OpenClawAdapter


def _adapter(tmp_path: Path) -> OpenClawAdapter:
    return OpenClawAdapter(
        endpoint=None,
        api_key=None,
        memory=ChromaMemoryClient(env="dev", tenant="t"),
        audit=AuditLog(tmp_path / "audit.log"),
        env="dev",
        tenant="t",
    )


def test_registry_contains_canonical_agents():
    for k in ("threat_hunter", "detection_engineer", "incident_triage", "report_writer", "memory_retriever"):
        assert k in AGENT_REGISTRY


def test_hunt_plan_via_local_planner(tmp_path):
    adapter = _adapter(tmp_path)
    results = adapter.run(
        task_kind="hunt",
        payload={"technique_ids": ["T1059.001"], "timeframe": "last_24h"},
        case_id="C-1",
    )
    assert len(results) == 1
    r = results[0]
    assert r.agent == "threat_hunter"
    assert r.status == "ok"
    hyps = r.output["hunt_plan"]["hypotheses"]
    assert hyps and hyps[0]["technique"] == "T1059.001"


def test_hunt_refuses_without_techniques(tmp_path):
    adapter = _adapter(tmp_path)
    results = adapter.run(task_kind="hunt", payload={}, case_id=None)
    assert results[0].status == "refused"


def test_detection_engineer_sigma(tmp_path):
    adapter = _adapter(tmp_path)
    results = adapter.run(
        task_kind="detect",
        payload={"technique_ids": ["T1059.001"], "target_siem": "sigma"},
    )
    assert results[0].status == "ok"
    assert results[0].output["rules"][0]["platform"] == "sigma"


def test_triage_severity(tmp_path):
    adapter = _adapter(tmp_path)
    results = adapter.run(
        task_kind="triage",
        payload={
            "alerts": [
                {"ts": "2026-05-01T01:00:00Z", "score": 6, "technique": "T1059.001", "iocs": ["1.1.1.1"]},
                {"ts": "2026-05-01T01:05:00Z", "score": 4, "technique": "T1071", "iocs": ["evil.example"]},
            ]
        },
        case_id="C-2",
    )
    out = results[0].output
    assert out["severity"] in ("medium", "high", "critical")
    assert "1.1.1.1" in out["iocs"]


def test_report_audience_validation(tmp_path):
    adapter = _adapter(tmp_path)
    ok = adapter.run(task_kind="report", payload={"audience": "exec", "summary": "x", "findings": ["a"]})
    assert ok[0].status == "ok"
    bad = adapter.run(task_kind="report", payload={"audience": "marketing"})
    assert bad[0].status == "refused"


def test_audit_log_appends(tmp_path):
    adapter = _adapter(tmp_path)
    adapter.run(task_kind="hunt", payload={"technique_ids": ["T1059.001"]})
    log = (tmp_path / "audit.log").read_text().strip().splitlines()
    assert any('"event": "agent.ok"' in line or '"event":"agent.ok"' in line for line in log)
