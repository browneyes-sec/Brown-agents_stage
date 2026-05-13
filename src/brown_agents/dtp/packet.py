"""Builders, finalizers, and audit helpers for DTP packets."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from ..memory.schema import TLP, Classification
from .schema import (
    ALWAYS_DRY_RUN_KINDS,
    DTPApproval,
    DTPEvidence,
    DTPExecutionMode,
    DTPSafety,
    DTPTaskKind,
    DTPTaskPacket,
    validate_packet,
)


def build_task_packet(
    *,
    kind: DTPTaskKind,
    title: str,
    description: str,
    requested_by: str,
    payload: dict[str, Any] | None = None,
    classification: Classification = "internal",
    tlp: TLP = "amber",
    case_id: str | None = None,
    memory_collections: list[str] | None = None,
    safety_profile: str = "defensive",
    execution_mode: DTPExecutionMode | None = None,
    scope_engagement_id: str | None = None,
    target_keys: list[str] | None = None,
    technique_ids: list[str] | None = None,
    approvals: list[DTPApproval] | None = None,
    parent_task_id: str | None = None,
) -> DTPTaskPacket:
    """Build and validate a DTP packet from primitive inputs.

    The default execution mode is `dry_run` for kinds in ALWAYS_DRY_RUN_KINDS,
    and `human_review` otherwise. Callers must opt in to `authorized` and
    supply a scope + approval; validation enforces this.
    """
    if execution_mode is None:
        execution_mode = "dry_run" if kind in ALWAYS_DRY_RUN_KINDS else "human_review"

    if safety_profile not in ("defensive", "redteam-scoped"):
        raise ValueError(f"invalid safety_profile: {safety_profile}")

    packet = DTPTaskPacket(
        task_id=str(uuid.uuid4()),
        kind=kind,
        title=title,
        description=description,
        requested_by=requested_by,
        payload=dict(payload or {}),
        classification=classification,
        tlp=tlp,
        evidence=DTPEvidence(
            case_id=case_id,
            memory_collections=list(memory_collections or []),
        ),
        safety=DTPSafety(
            safety_profile=safety_profile,  # type: ignore[arg-type]
            execution_mode=execution_mode,
            scope_engagement_id=scope_engagement_id,
            approvals=list(approvals or []),
            target_keys=list(target_keys or []),
            technique_ids=list(technique_ids or []),
        ),
        parent_task_id=parent_task_id,
    )
    validate_packet(packet)
    return packet


def finalize_packet(
    packet: DTPTaskPacket,
    *,
    trace_id: str | None = None,
    artifact_uris: list[str] | None = None,
) -> DTPTaskPacket:
    """Attach a trace id and any produced artifact URIs.

    Idempotent: re-finalizing extends artifact URIs but does not overwrite a
    previously-set trace id.
    """
    if trace_id is not None and packet.trace_id is None:
        packet.trace_id = trace_id
    if artifact_uris:
        packet.evidence.artifact_uris.extend(artifact_uris)
    validate_packet(packet)
    return packet


def refuse_packet(
    packet: DTPTaskPacket,
    *,
    reason: str,
    defensive_alternative: str | None = None,
) -> DTPTaskPacket:
    """Mark a packet refused. The packet remains auditable."""
    packet.safety.refused = True
    packet.safety.refusal_reason = reason
    packet.safety.defensive_alternative = defensive_alternative
    return packet


def packet_to_audit_detail(packet: DTPTaskPacket) -> dict[str, Any]:
    """Minimal subset of the packet suitable for the JSONL audit log."""
    return {
        "task_id": packet.task_id,
        "kind": packet.kind,
        "classification": packet.classification,
        "tlp": packet.tlp,
        "safety_profile": packet.safety.safety_profile,
        "execution_mode": packet.safety.execution_mode,
        "scope_engagement_id": packet.safety.scope_engagement_id,
        "technique_ids": list(packet.safety.technique_ids),
        "target_keys": list(packet.safety.target_keys),
        "refused": packet.safety.refused,
        "refusal_reason": packet.safety.refusal_reason,
        "case_id": packet.evidence.case_id,
    }


def utcnow() -> datetime:
    return datetime.now(UTC)
