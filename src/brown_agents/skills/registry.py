"""Skill registry. Discoverable, composable, versioned."""
from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass, field

from .base import BaseSkill, SkillPlan, SkillStep

logger = logging.getLogger(__name__)


@dataclass
class SkillRegistry:
    """In-memory registry of skills.

    Skills are addressed by name. The registry exposes manifest descriptions
    so the CLI / MCP layer can render a Vercel-style marketplace view.
    """

    _skills: dict[str, BaseSkill] = field(default_factory=dict)

    def register(self, skill: BaseSkill) -> None:
        if skill.name in self._skills:
            raise ValueError(f"skill '{skill.name}' already registered")
        self._skills[skill.name] = skill

    def get(self, name: str) -> BaseSkill | None:
        return self._skills.get(name)

    def names(self) -> list[str]:
        return sorted(self._skills.keys())

    def by_category(self, category: str) -> list[BaseSkill]:
        return [s for s in self._skills.values() if s.manifest().category == category]

    def by_capability(self, capability: str) -> list[BaseSkill]:
        return [s for s in self._skills.values() if capability in s.manifest().capabilities]

    def describe_all(self) -> list[dict]:
        return [
            s.manifest().to_dict() for s in sorted(self._skills.values(), key=lambda x: x.name)
        ]

    def compose(
        self,
        names: list[str],
        *,
        params: dict[str, dict] | None = None,
    ) -> SkillPlan:
        """Compose multiple skills into a single high-level plan.

        Each component skill produces its own ``SkillPlan`` in dry-run mode;
        the composed plan stitches them in order with shared approval gates.
        """
        params = params or {}
        steps: list[SkillStep] = []
        blocked: list[str] = []
        gates: list[str] = []
        refs: list[str] = []
        for n in names:
            sk = self.get(n)
            if sk is None:
                steps.append(
                    SkillStep(
                        title=f"missing skill: {n}",
                        action="skip",
                        rationale=f"skill {n} not installed",
                        safety_notes=[f"skill {n} not in registry"],
                    )
                )
                continue
            sub_plan = sk.plan(params.get(n, {}), None)
            steps.extend(sub_plan.steps)
            blocked.extend(sub_plan.blocked_actions)
            gates.extend(sub_plan.approval_gates)
            refs.extend(sub_plan.references)
        return SkillPlan(
            skill="compose",
            version="1.0.0",
            summary=f"Composed plan of {len(names)} skills",
            steps=steps,
            requires_approval=any((self.get(n) and self.get(n).manifest().requires_approval) for n in names),
            approval_gates=sorted(set(gates)),
            safety_notes=[
                "Composed plans inherit the strictest safety profile of any component.",
                "No step here executes automatically; each requires operator review.",
            ],
            references=sorted(set(refs)),
            blocked_actions=sorted(set(blocked)),
        )

    def __contains__(self, name: object) -> bool:
        return isinstance(name, str) and name in self._skills

    def __iter__(self) -> Iterable[BaseSkill]:
        return iter(self._skills.values())

    def __len__(self) -> int:
        return len(self._skills)


_DEFAULT: SkillRegistry | None = None


def default_skill_registry() -> SkillRegistry:
    """Module-level registry populated with shipped skills."""
    global _DEFAULT
    if _DEFAULT is None:
        _DEFAULT = SkillRegistry()
        register_default_skills(_DEFAULT)
    return _DEFAULT


def register_default_skills(reg: SkillRegistry) -> None:
    """Register the shipped skill set. Idempotent-ish: raises on duplicates."""
    from .builtins import (
        CkcPlanSkill,
        EmailNotifySkill,
        MemoryAuditSkill,
        PdfAuditReportSkill,
        PurpleExerciseSkill,
        ReassessmentSkill,
        ScheduleCronSkill,
        ServiceRetakeSkill,
    )

    for s in (
        PdfAuditReportSkill(),
        EmailNotifySkill(),
        ScheduleCronSkill(),
        ReassessmentSkill(),
        ServiceRetakeSkill(),
        PurpleExerciseSkill(),
        CkcPlanSkill(),
        MemoryAuditSkill(),
    ):
        reg.register(s)
