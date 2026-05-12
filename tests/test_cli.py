from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cli import bagents  # noqa: E402
from cli.tools import audit_tail, dump_manifests, validate_scope  # noqa: E402

yaml = pytest.importorskip("yaml")


def test_bagents_version_emits_json(capsys):
    rc = bagents.main(["version"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert "brown_agents" in out


def test_bagents_hunt_offline(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.log"))
    monkeypatch.delenv("CHROMA_PERSIST_DIR", raising=False)
    monkeypatch.delenv("CHROMA_HOST", raising=False)
    rc = bagents.main(["hunt", "--technique", "T1059.001", "--case", "C-T-1"])
    assert rc == 0
    parsed = json.loads(capsys.readouterr().out)
    assert parsed[0]["agent"] == "threat_hunter"
    assert parsed[0]["status"] == "ok"
    # audit log written
    assert (tmp_path / "audit.log").exists()


def test_bagents_hunt_refusal_nonzero(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.log"))
    with pytest.raises(SystemExit) as exc:
        # Missing --technique → argparse exit (code 2)
        bagents.main(["hunt"])
    assert exc.value.code == 2


def test_bagents_detect_sigma(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.log"))
    rc = bagents.main(["detect", "--technique", "T1059.001", "--target", "sigma"])
    assert rc == 0
    parsed = json.loads(capsys.readouterr().out)
    assert parsed[0]["output"]["rules"][0]["platform"] == "sigma"


def test_validate_scope_accepts_example(tmp_path, capsys, monkeypatch):
    # Make sure the example scope file validates and exits 0 (if unexpired).
    scope = REPO_ROOT / "config" / "scope.example.yaml"
    # Rewrite to a fresh expiry so the test isn't time-dependent.
    data = yaml.safe_load(scope.read_text())
    data["signed_at"] = "2026-04-01T00:00:00Z"
    data["expires_at"] = "2099-01-01T00:00:00Z"
    p = tmp_path / "scope.yaml"
    p.write_text(yaml.safe_dump(data))
    rc = validate_scope.main(["--path", str(p)])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert out["expired"] is False
    assert out["always_blocked_in_allowed"] == []


def test_validate_scope_detects_always_blocked_leak(tmp_path, capsys):
    bad = tmp_path / "bad.yaml"
    bad.write_text(
        "engagement_id: x\n"
        "authorized_by: x\n"
        "signed_at: 2026-04-01T00:00:00Z\n"
        "expires_at: 2099-01-01T00:00:00Z\n"
        "in_scope: []\n"
        "allowed_ttps: ['T1486']\n"  # ransomware in allowed → must be flagged
    )
    rc = validate_scope.main(["--path", str(bad)])
    out = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert "T1486" in out["always_blocked_in_allowed"]


def test_dump_manifests_outputs_canonical(capsys):
    rc = dump_manifests.main([])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    for k in ("threat_hunter", "detection_engineer", "incident_triage", "report_writer", "memory_retriever"):
        assert k in parsed


def test_audit_tail_filters(tmp_path, monkeypatch, capsys):
    log = tmp_path / "audit.log"
    log.write_text(
        '{"ts":"x","event":"agent.ok","trace_id":"t1","detail":{}}\n'
        '{"ts":"x","event":"agent.refused","trace_id":"t2","detail":{}}\n'
    )
    rc = audit_tail.main(["--path", str(log), "--event", "agent.refused"])
    parsed = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert len(parsed) == 1 and parsed[0]["event"] == "agent.refused"
