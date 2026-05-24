"""SuiteRunner: take a DTP packet through the orchestrator and tool registry.

This is the management-layer wrapper that the CLI's `brage run` command uses.
It binds together:

  * the DTP packet (canonical task envelope)
  * the orchestrator (agent dispatch + audit emission)
  * the tool registry (plan production for OSINT/validation tools)
  * RedTeamScope checks for redteam-scoped suites

The runner does NOT bypass any gate. It only routes.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from ..agents.base import AgentResult
from ..config import Settings, load_settings
from ..dtp.packet import packet_to_audit_detail, refuse_packet
from ..dtp.schema import DTPTaskPacket
from ..errors import BlockedAction, ScopeDenied
from ..governance.audit import AuditLog
from ..governance.scope import RedTeamScope, load_scope_from_file
from ..memory.chroma_client import ChromaMemoryClient
from ..orchestrator.openclaw_adapter import OpenClawAdapter
from ..tools.base import ToolResult
from ..tools.registry import ToolRegistry, default_registry
from .assessor import SuiteSpec

logger = logging.getLogger(__name__)


@dataclass
class SuiteRunResult:
    packet: DTPTaskPacket
    agent_results: list[AgentResult] = field(default_factory=list)
    tool_results: list[ToolResult] = field(default_factory=list)
    refused: bool = False
    refusal_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "packet": self.packet.to_dict(),
            "agents": [
                {
                    "agent": r.agent,
                    "status": r.status,
                    "trace_id": r.trace_id,
                    "reason": r.reason,
                    "output": r.output,
                }
                for r in self.agent_results
            ],
            "tools": [t.to_dict() for t in self.tool_results],
            "refused": self.refused,
            "refusal_reason": self.refusal_reason,
        }


class SuiteRunner:
    def __init__(
        self,
        *,
        settings: Settings | None = None,
        registry: ToolRegistry | None = None,
        memory: ChromaMemoryClient | None = None,
        audit: AuditLog | None = None,
    ) -> None:
        self.settings = settings or load_settings()
        self.registry = registry or default_registry()
        self.memory = memory or ChromaMemoryClient(
            env=self.settings.env,
            tenant=self.settings.tenant,
            persist_dir=str(self.settings.chroma.persist_dir)
            if self.settings.chroma.persist_dir
            else None,
            host=self.settings.chroma.host,
            port=self.settings.chroma.port,
        )
        self.audit = audit or AuditLog(self.settings.governance.audit_log_path)

    def run(
        self,
        *,
        suite: SuiteSpec,
        packet: DTPTaskPacket,
        dry_run: bool = True,
    ) -> SuiteRunResult:
        """Run a suite. `dry_run=True` always wins (forced dry-run mode for tools)."""
        result = SuiteRunResult(packet=packet)
        self.audit.emit_simple(
            "suite.start",
            trace_id=packet.task_id,
            agent=suite.name,
            **packet_to_audit_detail(packet),
        )

        # RedTeamScope gate for redteam-scoped suites.
        if suite.safety_profile == "redteam-scoped":
            try:
                self._enforce_scope(packet)
            except (ScopeDenied, BlockedAction) as e:
                self._mark_refused(result, reason=str(e))
                self.audit.emit_simple(
                    "scope.denied",
                    trace_id=packet.task_id,
                    agent=suite.name,
                    reason=str(e),
                )
                return result

        # Plan tool invocations (always dry-run if requested by the caller).
        for tool_name in suite.tools:
            tool = self.registry.get(tool_name)
            if tool is None:
                continue
            local_packet = packet
            if dry_run and packet.safety.execution_mode == "authorized":
                # Caller forced dry-run; do not invoke active tools live.
                local_packet = self._coerce_dry_run(packet)
            tool_result = tool.invoke(packet.payload, local_packet)
            result.tool_results.append(tool_result)
            self.audit.emit_simple(
                "tool.invoked",
                trace_id=packet.task_id,
                agent=tool_name,
                status=tool_result.status,
                safety_class=tool_result.safety_class,
            )

        # Dispatch agents through the existing orchestrator (where possible).
        adapter = OpenClawAdapter(
            endpoint=self.settings.openclaw.endpoint,
            api_key=self.settings.openclaw.api_key,
            memory=self.memory,
            audit=self.audit,
            env=self.settings.env,
            tenant=self.settings.tenant,
        )
        kind = _agent_task_kind_for(packet.kind)
        if kind is not None:
            agent_results = adapter.run(
                task_kind=kind,
                payload=dict(packet.payload),
                case_id=packet.evidence.case_id,
                classification=packet.classification,
                tlp=packet.tlp,
            )
            result.agent_results.extend(agent_results)
        else:
            self.audit.emit_simple(
                "suite.skip_agents",
                trace_id=packet.task_id,
                agent=suite.name,
                reason=f"no agent kind mapping for {packet.kind}",
            )

        self.audit.emit_simple(
            "suite.end",
            trace_id=packet.task_id,
            agent=suite.name,
            tool_count=len(result.tool_results),
            agent_count=len(result.agent_results),
        )
        return result

    def _enforce_scope(self, packet: DTPTaskPacket) -> None:
        scope_path = self.settings.governance.redteam_scope_file
        if scope_path is None or not scope_path.exists():
            raise ScopeDenied("REDTEAM_SCOPE_FILE not configured for redteam-scoped suite")
        scope: RedTeamScope = load_scope_from_file(scope_path)
        scope.check(
            target_keys=list(packet.safety.target_keys),
            ttps=list(packet.safety.technique_ids),
        )
        self.audit.emit_simple(
            "scope.loaded",
            trace_id=packet.task_id,
            engagement_id=scope.engagement_id,
        )

    def _mark_refused(self, result: SuiteRunResult, *, reason: str) -> None:
        refuse_packet(result.packet, reason=reason)
        result.refused = True
        result.refusal_reason = reason

    def _coerce_dry_run(self, packet: DTPTaskPacket) -> DTPTaskPacket:
        # Copy-with-override at the field level; the dataclass is mutable.
        # We don't deep-copy because the consumer (tool.invoke) only reads safety.
        from copy import deepcopy

        clone = deepcopy(packet)
        clone.safety.execution_mode = "dry_run"
        return clone


_AGENT_KIND_MAP: dict[str, str | None] = {
    "hunt": "hunt",
    "detect": "detect",
    "triage": "triage",
    "report": "report",
    "memory": "memory",
    "osint.enrich": "memory",
    "validation.plan": "detect",  # pair every validation with a detection draft
    "purple.exercise": "purple",
    "ckc.plan": "ckc",
    "audit.blueprint": "audit",
    "notify.plan": "notify",
    "schedule.plan": "schedule",
    "reassess.plan": "reassess",
    "retake.plan": "retake",
    "suite.assess": None,
    "tool.invoke": None,
}


def _agent_task_kind_for(dtp_kind: str) -> str | None:
    return _AGENT_KIND_MAP.get(dtp_kind)
