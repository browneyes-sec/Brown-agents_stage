"""BaseTool abstraction.

Tools are LangChain-style composable units. Each tool exposes:

  * `name`, `category`, `description`
  * `safety_class` (passive / active_dry_run / active_authorized)
  * `plan(params, packet)` — returns a `ToolPlan` (commands, rationale, sources)
  * `invoke(params, packet)` — by default, delegates to `plan(...)`. Subclasses
    that wrap a *truly passive* OSINT lookup may override to call an external
    API, but only if the framework owner has signed off and added the relevant
    config. In this scaffold, every tool stays at the plan layer to keep CI
    offline and to avoid any unauthorized external traffic.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import Any, Literal

from ..dtp.schema import DTPTaskPacket

ToolSafetyClass = Literal["passive", "active_dry_run", "active_authorized"]
ToolCategory = Literal["osint", "validation", "management", "mcp", "memory", "report"]

SAFETY_CLASSES: tuple[ToolSafetyClass, ...] = (
    "passive",
    "active_dry_run",
    "active_authorized",
)


@dataclass
class ToolPlan:
    """Human-reviewable plan a tool produces before any action."""

    commands: list[str] = field(default_factory=list)
    rationale: str = ""
    references: list[str] = field(default_factory=list)
    safety_notes: list[str] = field(default_factory=list)


@dataclass
class ToolResult:
    name: str
    status: Literal["ok", "refused", "error"]
    plan: ToolPlan | None = None
    output: dict[str, Any] = field(default_factory=dict)
    reason: str | None = None
    safety_class: ToolSafetyClass = "passive"
    sources: list[str] = field(default_factory=list)
    requires_scope: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status,
            "safety_class": self.safety_class,
            "requires_scope": self.requires_scope,
            "plan": None
            if self.plan is None
            else {
                "commands": list(self.plan.commands),
                "rationale": self.plan.rationale,
                "references": list(self.plan.references),
                "safety_notes": list(self.plan.safety_notes),
            },
            "output": self.output,
            "reason": self.reason,
            "sources": list(self.sources),
        }


class BaseTool(abc.ABC):
    """All tools subclass this."""

    name: str = "base"
    category: ToolCategory = "management"
    description: str = ""
    safety_class: ToolSafetyClass = "passive"
    requires_scope: bool = False
    references: list[str] = []

    @abc.abstractmethod
    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan: ...

    def invoke(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolResult:
        """Default invocation is plan-only.

        Subclasses that genuinely need to perform a network call (e.g. a
        WHOIS lookup against a public registry) may override, but must:
          * respect `packet.safety.execution_mode`
          * refuse on `dry_run`
          * confirm scope when `requires_scope`
        """
        if (
            self.requires_scope
            and packet.safety.execution_mode == "authorized"
            and not packet.safety.scope_engagement_id
        ):
            return ToolResult(
                name=self.name,
                status="refused",
                reason="active execution requires a scoped engagement",
                safety_class=self.safety_class,
                requires_scope=self.requires_scope,
            )
        plan = self.plan(params, packet)
        return ToolResult(
            name=self.name,
            status="ok",
            plan=plan,
            output={"mode": packet.safety.execution_mode},
            safety_class=self.safety_class,
            requires_scope=self.requires_scope,
            sources=list(self.references),
        )

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "category": self.category,
            "description": self.description,
            "safety_class": self.safety_class,
            "requires_scope": self.requires_scope,
            "references": list(self.references),
        }
