"""Defensive Tasking Protocol (DTP).

The DTP is the canonical wire format for tasks moving between the CLI, the
orchestrator, agents, tools, and (later) MCP clients. It captures:

  * task identity, audience, and case linkage
  * authorization context (scope reference, approvals, execution mode)
  * evidence/classification/TLP metadata
  * safety gate state (dry-run vs. authorized-action, refusal reasons)

Every DTP packet is auditable and serializable to JSON. The schema is defined
in `schema.py`; helpers for building, signing (lightweight), and validating
packets live in `packet.py`.

This module is dependency-light on purpose so it can be imported from the CLI,
the MCP stub, and tools without pulling chromadb / httpx / pyyaml.
"""
from __future__ import annotations

from .packet import (
    build_task_packet,
    finalize_packet,
    packet_to_audit_detail,
    refuse_packet,
)
from .schema import (
    ALWAYS_DRY_RUN_KINDS,
    DTP_SCHEMA_VERSION,
    DTPApproval,
    DTPEvidence,
    DTPExecutionMode,
    DTPSafety,
    DTPTaskKind,
    DTPTaskPacket,
    validate_packet,
)

__all__ = [
    "ALWAYS_DRY_RUN_KINDS",
    "DTPApproval",
    "DTPEvidence",
    "DTPExecutionMode",
    "DTPSafety",
    "DTPTaskKind",
    "DTPTaskPacket",
    "DTP_SCHEMA_VERSION",
    "build_task_packet",
    "finalize_packet",
    "packet_to_audit_detail",
    "refuse_packet",
    "validate_packet",
]
