"""Skills layer — Vercel-style modular integrations for Brown-agents.

A *skill* is a discoverable, composable, versioned capability bundle. Think
of it as the Brown-agents equivalent of a Vercel template/integration: a
declarative manifest plus a small handler class that knows how to validate
inputs, render a dry-run plan, compose with other skills, and (with explicit
approval) hand off an actionable plan to operators.

Skills are intentionally narrow:

  * They never execute privileged actions on their own. They produce
    `SkillPlan` objects that humans review and operators run with their own
    credentials.
  * They are always *dry-run by default*. Side-effecting modes (sending email,
    creating cron jobs, generating PDFs to disk) require an explicit
    `--approve` flag at the CLI layer and a configured destination.
  * They cannot bypass the framework's safety gates. Skills wrap tools,
    agents, and management primitives; they do not replace them.

Lifecycle verbs:

  ``list``     - enumerate installed skills
  ``discover`` - inspect a skill's manifest and capabilities
  ``validate`` - check inputs against the skill's input schema
  ``run``      - produce a `SkillPlan` (dry-run by default)
  ``compose``  - chain multiple skills into a single workflow plan
  ``install``  - registry-level stub for future package install flow
"""
from __future__ import annotations

from .base import (
    BaseSkill,
    SkillCapability,
    SkillManifest,
    SkillPlan,
    SkillResult,
    SkillStep,
)
from .registry import SkillRegistry, default_skill_registry, register_default_skills

__all__ = [
    "BaseSkill",
    "SkillCapability",
    "SkillManifest",
    "SkillPlan",
    "SkillRegistry",
    "SkillResult",
    "SkillStep",
    "default_skill_registry",
    "register_default_skills",
]
