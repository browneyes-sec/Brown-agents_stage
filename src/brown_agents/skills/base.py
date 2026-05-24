"""BaseSkill, SkillManifest, SkillPlan — the skill protocol.

Skills resemble Vercel integrations: declarative metadata + a tiny handler.
Everything stays auditable and dry-run by default.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import Any, Literal

from ..dtp.schema import DTPTaskPacket

SkillCapability = Literal[
    "report.pdf",
    "notify.email",
    "schedule.cron",
    "assessment.reassess",
    "assessment.retake",
    "compose",
    "ckc.plan",
    "purple.exercise",
    "memory.audit",
]


SkillCategory = Literal[
    "reporting",
    "notification",
    "automation",
    "assessment",
    "purple",
    "killchain",
    "memory",
    "compose",
]


@dataclass
class SkillManifest:
    """Declarative description of a skill.

    Mirrors the spirit of a Vercel integration manifest: a stable identifier,
    a semantic version, a set of capabilities, and a typed input schema.
    """

    name: str
    version: str
    category: SkillCategory
    summary: str
    description: str
    capabilities: list[SkillCapability]
    inputs: dict[str, str] = field(default_factory=dict)
    outputs: dict[str, str] = field(default_factory=dict)
    requires_approval: bool = True
    safety_profile: Literal["defensive", "redteam-scoped"] = "defensive"
    composes_with: list[str] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "category": self.category,
            "summary": self.summary,
            "description": self.description,
            "capabilities": list(self.capabilities),
            "inputs": dict(self.inputs),
            "outputs": dict(self.outputs),
            "requires_approval": self.requires_approval,
            "safety_profile": self.safety_profile,
            "composes_with": list(self.composes_with),
            "references": list(self.references),
            "tags": list(self.tags),
        }


@dataclass
class SkillStep:
    """A single reviewable step inside a skill plan."""

    title: str
    action: str
    rationale: str = ""
    target: str | None = None
    safety_notes: list[str] = field(default_factory=list)
    requires_approval: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "action": self.action,
            "rationale": self.rationale,
            "target": self.target,
            "safety_notes": list(self.safety_notes),
            "requires_approval": self.requires_approval,
        }


@dataclass
class SkillPlan:
    """A dry-run plan produced by a skill.

    Operators review and run the steps manually. The framework never executes
    a `SkillPlan` step on its own.
    """

    skill: str
    version: str
    summary: str
    steps: list[SkillStep] = field(default_factory=list)
    requires_approval: bool = True
    approval_gates: list[str] = field(default_factory=list)
    safety_notes: list[str] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    blocked_actions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "skill": self.skill,
            "version": self.version,
            "summary": self.summary,
            "steps": [s.to_dict() for s in self.steps],
            "requires_approval": self.requires_approval,
            "approval_gates": list(self.approval_gates),
            "safety_notes": list(self.safety_notes),
            "references": list(self.references),
            "blocked_actions": list(self.blocked_actions),
        }


@dataclass
class SkillResult:
    """Result envelope returned by a skill invocation."""

    name: str
    status: Literal["ok", "refused", "error"]
    plan: SkillPlan | None = None
    output: dict[str, Any] = field(default_factory=dict)
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status,
            "plan": None if self.plan is None else self.plan.to_dict(),
            "output": self.output,
            "reason": self.reason,
        }


class BaseSkill(abc.ABC):
    """All skills subclass this.

    A skill MUST declare a manifest (``manifest()``) and implement ``plan``.
    ``invoke`` defaults to ``plan`` — there is no side-effecting default.
    Skills that need to perform any real action must override ``invoke`` and
    require an explicit ``approve=True`` parameter plus the appropriate
    destination configuration.
    """

    @classmethod
    @abc.abstractmethod
    def manifest(cls) -> SkillManifest: ...

    @property
    def name(self) -> str:
        return self.manifest().name

    @property
    def version(self) -> str:
        return self.manifest().version

    @abc.abstractmethod
    def plan(self, params: dict[str, Any], packet: DTPTaskPacket | None = None) -> SkillPlan: ...

    def validate(self, params: dict[str, Any]) -> list[str]:
        """Return a list of human-readable validation errors; empty when ok."""
        manifest = self.manifest()
        missing = [k for k in manifest.inputs if k not in params and not params.get(k)]
        return [f"missing required input: {k}" for k in missing]

    def invoke(
        self,
        params: dict[str, Any],
        packet: DTPTaskPacket | None = None,
        *,
        approve: bool = False,
    ) -> SkillResult:
        errors = self.validate(params)
        if errors:
            return SkillResult(
                name=self.name,
                status="refused",
                reason="; ".join(errors),
            )
        plan = self.plan(params, packet)
        if approve and self.manifest().requires_approval:
            return SkillResult(
                name=self.name,
                status="refused",
                plan=plan,
                reason=(
                    "skill requires a documented two-person approval gate; "
                    "supply --approver and --second-approver at the operator layer"
                ),
            )
        return SkillResult(name=self.name, status="ok", plan=plan)
