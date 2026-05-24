"""Cyber Kill Chain engine — defensive mapping for Brown-agents.

This package owns the 8-phase Cyber Kill Chain reference used across
brown-agents. The model combines Lockheed Martin's original 7 phases with
Microsoft's 8th 'Monetization' phase. All planning is framed defensively:

  * allowed probes per phase (passive-first; active only with scope)
  * required approvals + evidence requirements
  * blocked actions (offensive automation that is refused regardless of scope)
  * detection outputs (Sigma/KQL/SPL/ATT&CK mappings)

Operators use the engine via:

  * ``brage ckc phases`` — list phases
  * ``brage ckc plan --phase ... --target ... --scope ...`` — per-phase plan
  * ``brage ckc map --operation ...`` — map a Brown-agents operation to CKC
  * the ``ckc.plan`` skill — render the plan as a SkillPlan
"""
from __future__ import annotations

from .engine import (
    CKC_PHASES,
    KillChainPhase,
    list_phases,
    map_operation,
    plan_for,
)

__all__ = [
    "CKC_PHASES",
    "KillChainPhase",
    "list_phases",
    "map_operation",
    "plan_for",
]
