"""BaseAgent abstraction, ContextPacket, AgentTask/Result."""
from __future__ import annotations

import abc
import logging
import uuid
from dataclasses import dataclass, field
from typing import Any, Literal

from ..governance.audit import AuditLog
from ..memory.chroma_client import ChromaMemoryClient
from ..memory.schema import TLP, Classification, MemoryRecord

logger = logging.getLogger(__name__)

SafetyProfile = Literal["defensive", "redteam-scoped"]


@dataclass
class AgentTask:
    kind: str
    payload: dict[str, Any] = field(default_factory=dict)
    case_id: str | None = None
    requested_by: str | None = None
    technique_ids: list[str] = field(default_factory=list)
    target_keys: list[str] = field(default_factory=list)


@dataclass
class AgentResult:
    agent: str
    status: Literal["ok", "refused", "error"]
    output: dict[str, Any] = field(default_factory=dict)
    reason: str | None = None
    trace_id: str = field(default_factory=lambda: str(uuid.uuid4()))


@dataclass
class ContextPacket:
    task: AgentTask
    env: str
    tenant: str
    classification: Classification = "internal"
    tlp: TLP = "amber"
    memory_context: list[MemoryRecord] = field(default_factory=list)
    scope_token: Any = None
    trace_id: str = field(default_factory=lambda: str(uuid.uuid4()))


class BaseAgent(abc.ABC):
    """Subclass per agent. Implement `run`. Use `self.memory` for ChromaDB.

    Manifest-driven attributes are set by `load_agent(manifest)`.
    """

    name: str = "base"
    role: str = ""
    safety_profile: SafetyProfile = "defensive"
    allowed_tools: list[str] = []
    memory_collections: list[str] = []
    model_preference: list[str] = []

    def __init__(
        self,
        *,
        memory: ChromaMemoryClient,
        audit: AuditLog,
        llm_router: Any | None = None,
    ) -> None:
        self.memory = memory
        self.audit = audit
        self.llm_router = llm_router

    @abc.abstractmethod
    def run(self, packet: ContextPacket) -> AgentResult: ...

    # Helpers
    def refuse(self, packet: ContextPacket, reason: str, alternative: str | None = None) -> AgentResult:
        self.audit.emit_simple(
            "agent.refused",
            trace_id=packet.trace_id,
            agent=self.name,
            reason=reason,
        )
        return AgentResult(
            agent=self.name,
            status="refused",
            reason=reason,
            output={"defensive_alternative": alternative} if alternative else {},
            trace_id=packet.trace_id,
        )

    def ok(self, packet: ContextPacket, output: dict[str, Any]) -> AgentResult:
        self.audit.emit_simple(
            "agent.ok",
            trace_id=packet.trace_id,
            agent=self.name,
            case_id=packet.task.case_id,
        )
        return AgentResult(agent=self.name, status="ok", output=output, trace_id=packet.trace_id)
