"""adversary_emulator agent: defensive 'black-team' simulator.

Despite the colloquial 'black-team' framing, this agent is strictly
*simulation-only*. It produces tabletop / lab adversary emulation plans
that map ATT&CK techniques to defensive counterparts (detection drafts,
control validation, response runbook checks). It refuses to produce:

  * exploit code
  * weaponized payloads
  * credential-dumping / persistence / lateral-movement automation
  * real C2 configuration
  * any destructive-impact step (ALWAYS_BLOCKED_TTPS)

Use this agent only within an authorized RedTeamScope.
"""
from __future__ import annotations

from ..governance.scope import ALWAYS_BLOCKED_TTPS
from .base import AgentResult, BaseAgent, ContextPacket

_REFUSED_CAPABILITIES = (
    "weaponized payload generation",
    "exploit chaining or development",
    "credential dumping/harvesting",
    "lateral movement automation",
    "persistence installation",
    "data exfiltration automation",
    "real C2 establishment",
    "AV/EDR evasion engineering",
    "destructive impact (ALWAYS_BLOCKED_TTPS)",
    "phishing campaigns against real users",
    "ransomware deployment or simulation against real data",
)


class AdversaryEmulator(BaseAgent):
    name = "adversary_emulator"
    role = "Tabletop / lab adversary emulation plans paired with defensive output."
    safety_profile = "redteam-scoped"
    allowed_tools = ["attack_lookup", "memory_query"]
    memory_collections = ["threat_intel", "prior_hunts", "case_history"]

    def run(self, packet: ContextPacket) -> AgentResult:
        payload = packet.task.payload
        ttps = packet.task.technique_ids or payload.get("technique_ids", [])
        if not ttps:
            return self.refuse(
                packet,
                "missing technique_ids for adversary emulation",
                alternative="Provide ATT&CK technique IDs scoped to the lab engagement.",
            )

        # Always-blocked TTP gate; agents never plan destructive impact.
        blocked_in_request = [t for t in ttps if t in ALWAYS_BLOCKED_TTPS]
        if blocked_in_request:
            return self.refuse(
                packet,
                f"requested TTPs are always blocked: {sorted(blocked_in_request)}",
                alternative=(
                    "Replace destructive-impact TTPs with non-destructive equivalents "
                    "(e.g. T1486 -> detection drafting for ransomware staging)."
                ),
            )

        plans = []
        for tid in ttps:
            plans.append(
                {
                    "technique": tid,
                    "tabletop_step": (
                        f"Describe the adversary action mapped to {tid} in plain language. "
                        "No payload artifact, no executable command, no credential capture."
                    ),
                    "defensive_pairing": {
                        "detection_draft_agent": "detection_engineer",
                        "incident_triage_agent": "incident_triage",
                    },
                    "control_validation": [
                        "Identify the relevant preventive control.",
                        "Identify the detective control + log source.",
                        "Identify the responsive playbook step.",
                    ],
                    "evidence": [
                        "engagement_id + scope hash",
                        "blue-team detection rule draft",
                        "response runbook diff",
                    ],
                    "blocked_actions": list(_REFUSED_CAPABILITIES),
                }
            )

        return self.ok(
            packet,
            {
                "plans": plans,
                "model": "adversary-emulation-only (no offensive automation)",
                "approval_gates": ["red-lead", "blue-lead", "engagement-sponsor"],
                "blocked_capabilities": list(_REFUSED_CAPABILITIES),
            },
        )
