"""purple_operator agent: orchestrate defensive purple-team exercises.

Coordinates the red/blue handshake for an authorized purple exercise:

  * loads the engagement scope (refuses if missing/expired)
  * pairs each emulated TTP with a detection counterpart
  * emits a per-TTP exercise plan (no exploit payloads, no real C2)

The agent NEVER produces weaponized output, exploit code, or real C2
configuration. Its output is a coordination plan + detection drafts.
"""
from __future__ import annotations

from .base import AgentResult, BaseAgent, ContextPacket


class PurpleOperator(BaseAgent):
    name = "purple_operator"
    role = "Coordinate authorized purple-team exercises (defensive validation)."
    safety_profile = "redteam-scoped"
    allowed_tools = ["scope_validate", "attack_lookup", "memory_query"]
    memory_collections = ["threat_intel", "prior_hunts", "detection_library", "case_history"]

    def run(self, packet: ContextPacket) -> AgentResult:
        payload = packet.task.payload
        ttps = packet.task.technique_ids or payload.get("technique_ids", [])
        if not ttps:
            return self.refuse(
                packet,
                "missing technique_ids for purple exercise",
                alternative="Provide ATT&CK technique IDs (e.g. T1059.001) bound by your engagement scope.",
            )

        exercises = []
        for tid in ttps:
            exercises.append(
                {
                    "technique": tid,
                    "emulation_step": (
                        f"Tabletop walk-through of {tid} in the engagement lab. "
                        "No payload, no real C2, no destructive action."
                    ),
                    "blue_team_objective": (
                        f"Verify detection and response for {tid}: SIEM rule, EDR alert, IR runbook."
                    ),
                    "detection_pairing": {
                        "agent": "detection_engineer",
                        "task": {"technique_ids": [tid], "target_siem": "sigma"},
                    },
                    "evidence": [
                        "engagement-scope ID",
                        "approval gate timestamps",
                        "detection draft (Sigma/KQL)",
                        "lessons-learned note",
                    ],
                    "blocked": [
                        "weaponized payload generation",
                        "credential dumping",
                        "lateral movement automation",
                        "persistence installation",
                        "data exfiltration",
                    ],
                }
            )

        return self.ok(
            packet,
            {
                "exercises": exercises,
                "approval_gates": ["red-lead", "blue-lead", "engagement-sponsor"],
                "safety_notes": [
                    "Purple operator never executes offensive automation.",
                    "All steps emit plans for human operators to review and run under scope.",
                ],
            },
        )
