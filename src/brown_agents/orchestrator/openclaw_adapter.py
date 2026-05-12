"""OpenClaw adapter. Falls back to LocalPlanner when OpenClaw is unreachable/unconfigured."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from ..agents import AGENT_REGISTRY
from ..agents.base import AgentResult, ContextPacket
from ..governance.audit import AuditLog
from ..memory.chroma_client import ChromaMemoryClient
from .planner import LocalPlanner

logger = logging.getLogger(__name__)


class OpenClawUnavailable(RuntimeError):
    """OpenClaw is not reachable. Adapter falls back; callers can also inspect this."""


@dataclass
class OpenClawAdapter:
    """Thin adapter around OpenClaw orchestration.

    For now, this provides a stable internal API that:
      - tries OpenClaw via HTTP if configured,
      - otherwise uses LocalPlanner so the framework remains functional offline.

    The real OpenClaw client is plug-in style: we attempt to import `openclaw` and
    use it if present; otherwise we always fall back. This keeps the dependency
    optional and the system testable.
    """

    endpoint: str | None
    api_key: str | None
    memory: ChromaMemoryClient
    audit: AuditLog
    env: str
    tenant: str

    def _has_openclaw(self) -> bool:
        if not (self.endpoint and self.api_key):
            return False
        try:
            import openclaw  # type: ignore  # noqa: F401
        except ImportError:
            return False
        return True

    def run(
        self,
        *,
        task_kind: str,
        payload: dict[str, Any],
        case_id: str | None = None,
        classification: str = "internal",
        tlp: str = "amber",
        llm_router: Any | None = None,
    ) -> list[AgentResult]:
        if self._has_openclaw():
            try:
                return self._run_openclaw(
                    task_kind=task_kind,
                    payload=payload,
                    case_id=case_id,
                    classification=classification,
                    tlp=tlp,
                    llm_router=llm_router,
                )
            except OpenClawUnavailable as e:
                logger.warning("openclaw unavailable: %s — falling back to local planner", e)

        return self._run_local(
            task_kind=task_kind,
            payload=payload,
            case_id=case_id,
            classification=classification,
            tlp=tlp,
            llm_router=llm_router,
        )

    def _run_openclaw(self, **_: Any) -> list[AgentResult]:
        raise OpenClawUnavailable("openclaw integration is a stub; populate when SDK is selected")

    def _run_local(
        self,
        *,
        task_kind: str,
        payload: dict[str, Any],
        case_id: str | None,
        classification: str,
        tlp: str,
        llm_router: Any | None,
    ) -> list[AgentResult]:
        plan = LocalPlanner().plan(task_kind=task_kind, payload=payload, case_id=case_id)
        results: list[AgentResult] = []
        for step in plan.steps:
            cls = AGENT_REGISTRY.get(step.agent)
            if cls is None:
                self.audit.emit_simple(
                    "agent.missing", trace_id="local", agent=step.agent, reason="not_registered"
                )
                continue
            agent = cls(memory=self.memory, audit=self.audit, llm_router=llm_router)
            packet = ContextPacket(
                task=step.task,
                env=self.env,
                tenant=self.tenant,
                classification=classification,  # type: ignore[arg-type]
                tlp=tlp,  # type: ignore[arg-type]
            )
            self.audit.emit_simple(
                "packet.built",
                trace_id=packet.trace_id,
                agent=step.agent,
                case_id=case_id,
                kind=step.task.kind,
            )
            result = agent.run(packet)
            results.append(result)
        return results
