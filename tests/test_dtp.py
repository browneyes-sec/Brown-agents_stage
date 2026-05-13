"""DTP schema, builder, and validation tests."""
from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from brown_agents.dtp import (
    DTP_SCHEMA_VERSION,
    DTPApproval,
    build_task_packet,
    finalize_packet,
    packet_to_audit_detail,
    refuse_packet,
    validate_packet,
)


def test_build_packet_default_dry_run_for_tool_invoke():
    p = build_task_packet(
        kind="tool.invoke",
        title="t",
        description="d",
        requested_by="me",
    )
    assert p.safety.execution_mode == "dry_run"
    assert p.schema_version == DTP_SCHEMA_VERSION


def test_build_packet_default_human_review_for_hunt():
    p = build_task_packet(kind="hunt", title="t", description="d", requested_by="me")
    assert p.safety.execution_mode == "human_review"


def test_authorized_tool_invoke_requires_scope_and_approval():
    with pytest.raises(ValueError):
        build_task_packet(
            kind="tool.invoke",
            title="t",
            description="d",
            requested_by="me",
            execution_mode="authorized",
        )


def test_authorized_tool_invoke_with_scope_and_approval():
    p = build_task_packet(
        kind="tool.invoke",
        title="t",
        description="d",
        requested_by="me",
        execution_mode="authorized",
        scope_engagement_id="ENG-1",
        approvals=[
            DTPApproval(approver="lead@ex", approved_at=datetime.now(UTC), reason="lab"),
        ],
        safety_profile="redteam-scoped",
    )
    assert p.safety.execution_mode == "authorized"


def test_tlp_red_requires_restricted_classification():
    with pytest.raises(ValueError):
        build_task_packet(
            kind="hunt",
            title="t",
            description="d",
            requested_by="me",
            tlp="red",
            classification="internal",
        )


def test_refuse_marks_packet_and_keeps_record():
    p = build_task_packet(kind="hunt", title="t", description="d", requested_by="me")
    refuse_packet(p, reason="missing technique_ids", defensive_alternative="provide ATT&CK ids")
    assert p.safety.refused is True
    assert p.safety.refusal_reason == "missing technique_ids"
    assert p.safety.defensive_alternative == "provide ATT&CK ids"


def test_finalize_attaches_trace_and_artifacts():
    p = build_task_packet(kind="hunt", title="t", description="d", requested_by="me")
    finalize_packet(p, trace_id="trace-1", artifact_uris=["s3://bucket/k"])
    assert p.trace_id == "trace-1"
    assert "s3://bucket/k" in p.evidence.artifact_uris


def test_to_dict_round_trip_json_serializable():
    p = build_task_packet(kind="osint.enrich", title="t", description="d", requested_by="me")
    data = json.dumps(p.to_dict(), sort_keys=True)
    parsed = json.loads(data)
    assert parsed["kind"] == "osint.enrich"
    assert parsed["schema_version"] == DTP_SCHEMA_VERSION


def test_validate_rejects_unknown_kind():
    p = build_task_packet(kind="hunt", title="t", description="d", requested_by="me")
    p.kind = "not_a_kind"  # type: ignore[assignment]
    with pytest.raises(ValueError):
        validate_packet(p)


def test_audit_detail_subset_is_minimal():
    p = build_task_packet(
        kind="validation.plan",
        title="t",
        description="d",
        requested_by="me",
        technique_ids=["T1059.001"],
        target_keys=["cidr:10.0.0.0/16"],
        safety_profile="redteam-scoped",
    )
    detail = packet_to_audit_detail(p)
    assert detail["kind"] == "validation.plan"
    assert detail["technique_ids"] == ["T1059.001"]
    assert detail["target_keys"] == ["cidr:10.0.0.0/16"]
    assert "payload" not in detail


def test_redteam_scoped_authorized_requires_scope_id():
    with pytest.raises(ValueError):
        build_task_packet(
            kind="report",
            title="t",
            description="d",
            requested_by="me",
            safety_profile="redteam-scoped",
            execution_mode="authorized",
        )
