"""DTP schema. Pure dataclasses + Literals so the module imports without optional deps.

A DTP packet is the canonical envelope handed to agents, tools, the orchestrator,
and the MCP stub. The fields are stable across versions; bump
`DTP_SCHEMA_VERSION` on any breaking change.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

from ..memory.schema import TLP, Classification

DTP_SCHEMA_VERSION = 1

DTPTaskKind = Literal[
    # Defensive workflows
    "hunt",
    "detect",
    "triage",
    "report",
    "memory",
    # OSINT / recon enrichment (passive, no probes)
    "osint.enrich",
    # Authorized validation planning (perimeter/web/api, dry-run by default)
    "validation.plan",
    # Authorized purple-team exercise planning (always dry-run by default)
    "purple.exercise",
    # Cyber Kill Chain defensive mapping
    "ckc.plan",
    # Audit and reporting flows
    "audit.blueprint",
    "notify.plan",
    "schedule.plan",
    "reassess.plan",
    "retake.plan",
    # Skill invocation envelope (Vercel-style composable skills)
    "skill.invoke",
    "skill.compose",
    # Suite assessment & meta operations
    "suite.assess",
    # Tool invocation envelope (LangChain-style composable tools)
    "tool.invoke",
]

DTPExecutionMode = Literal[
    "dry_run",          # plan only, no live action
    "human_review",     # plan emitted, awaits human approval
    "authorized",       # scope-approved live action; framework still gates
]

DTPSafetyProfile = Literal["defensive", "redteam-scoped"]

# Kinds that MUST always run dry by default; an authorized run requires an
# explicit approval reference plus a valid RedTeamScope.
ALWAYS_DRY_RUN_KINDS: frozenset[str] = frozenset(
    {
        "validation.plan",
        "tool.invoke",
        "purple.exercise",
        "skill.invoke",
        "skill.compose",
        "notify.plan",
        "schedule.plan",
    }
)


@dataclass
class DTPApproval:
    """A documented approval gate. Two-person rule for redteam-scoped work."""

    approver: str
    approved_at: datetime
    reason: str
    second_approver: str | None = None


@dataclass
class DTPEvidence:
    """Where evidence for / produced by the task lives."""

    case_id: str | None = None
    memory_collections: list[str] = field(default_factory=list)
    artifact_uris: list[str] = field(default_factory=list)
    redactions: list[str] = field(default_factory=list)


@dataclass
class DTPSafety:
    """Safety state attached to the packet."""

    safety_profile: DTPSafetyProfile = "defensive"
    execution_mode: DTPExecutionMode = "dry_run"
    scope_engagement_id: str | None = None
    approvals: list[DTPApproval] = field(default_factory=list)
    target_keys: list[str] = field(default_factory=list)
    technique_ids: list[str] = field(default_factory=list)
    refused: bool = False
    refusal_reason: str | None = None
    defensive_alternative: str | None = None


@dataclass
class DTPTaskPacket:
    """Canonical task packet."""

    task_id: str
    kind: DTPTaskKind
    title: str
    description: str
    requested_by: str
    payload: dict[str, Any]
    classification: Classification = "internal"
    tlp: TLP = "amber"
    evidence: DTPEvidence = field(default_factory=DTPEvidence)
    safety: DTPSafety = field(default_factory=DTPSafety)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    parent_task_id: str | None = None
    trace_id: str | None = None
    schema_version: int = DTP_SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "task_id": self.task_id,
            "kind": self.kind,
            "title": self.title,
            "description": self.description,
            "requested_by": self.requested_by,
            "payload": self.payload,
            "classification": self.classification,
            "tlp": self.tlp,
            "evidence": {
                "case_id": self.evidence.case_id,
                "memory_collections": list(self.evidence.memory_collections),
                "artifact_uris": list(self.evidence.artifact_uris),
                "redactions": list(self.evidence.redactions),
            },
            "safety": {
                "safety_profile": self.safety.safety_profile,
                "execution_mode": self.safety.execution_mode,
                "scope_engagement_id": self.safety.scope_engagement_id,
                "approvals": [
                    {
                        "approver": a.approver,
                        "approved_at": a.approved_at.astimezone(UTC).isoformat(),
                        "reason": a.reason,
                        "second_approver": a.second_approver,
                    }
                    for a in self.safety.approvals
                ],
                "target_keys": list(self.safety.target_keys),
                "technique_ids": list(self.safety.technique_ids),
                "refused": self.safety.refused,
                "refusal_reason": self.safety.refusal_reason,
                "defensive_alternative": self.safety.defensive_alternative,
            },
            "created_at": self.created_at.astimezone(UTC).isoformat(),
            "parent_task_id": self.parent_task_id,
            "trace_id": self.trace_id,
        }


_VALID_CLASSIFICATIONS: frozenset[str] = frozenset({"public", "internal", "restricted"})
_VALID_TLPS: frozenset[str] = frozenset({"white", "green", "amber", "red"})
_VALID_KINDS: frozenset[str] = frozenset(
    {
        "hunt",
        "detect",
        "triage",
        "report",
        "memory",
        "osint.enrich",
        "validation.plan",
        "purple.exercise",
        "ckc.plan",
        "audit.blueprint",
        "notify.plan",
        "schedule.plan",
        "reassess.plan",
        "retake.plan",
        "skill.invoke",
        "skill.compose",
        "suite.assess",
        "tool.invoke",
    }
)
_VALID_MODES: frozenset[str] = frozenset({"dry_run", "human_review", "authorized"})


def validate_packet(packet: DTPTaskPacket) -> None:
    """Raise ValueError on schema violations.

    Centralized so the CLI, orchestrator, and MCP stub share rules.
    """
    if not packet.task_id:
        raise ValueError("task_id is required")
    if packet.kind not in _VALID_KINDS:
        raise ValueError(f"invalid kind: {packet.kind}")
    if packet.classification not in _VALID_CLASSIFICATIONS:
        raise ValueError(f"invalid classification: {packet.classification}")
    if packet.tlp not in _VALID_TLPS:
        raise ValueError(f"invalid tlp: {packet.tlp}")
    if packet.safety.execution_mode not in _VALID_MODES:
        raise ValueError(f"invalid execution_mode: {packet.safety.execution_mode}")
    if packet.tlp == "red" and packet.classification != "restricted":
        raise ValueError("tlp=red requires classification=restricted")

    if packet.kind in ALWAYS_DRY_RUN_KINDS and packet.safety.execution_mode == "authorized":
        # Authorized live action requires scope + at least one approval.
        if not packet.safety.scope_engagement_id:
            raise ValueError(
                f"kind {packet.kind} in 'authorized' mode requires scope_engagement_id"
            )
        if not packet.safety.approvals:
            raise ValueError(
                f"kind {packet.kind} in 'authorized' mode requires at least one approval"
            )

    if (
        packet.safety.safety_profile == "redteam-scoped"
        and not packet.safety.scope_engagement_id
        and packet.safety.execution_mode != "dry_run"
    ):
        raise ValueError(
            "redteam-scoped packets must reference a scope unless execution_mode=dry_run"
        )
