"""retake_planner agent: narrow control retest planning."""
from __future__ import annotations

from .base import AgentResult, BaseAgent, ContextPacket


class RetakePlanner(BaseAgent):
    name = "retake_planner"
    role = "Plan a focused control-retest against a specific service."
    safety_profile = "defensive"
    allowed_tools = ["memory_query"]
    memory_collections = ["case_history", "detection_library", "reports"]

    def run(self, packet: ContextPacket) -> AgentResult:
        payload = packet.task.payload
        service = payload.get("service")
        controls = payload.get("controls", [])
        if not service:
            return self.refuse(packet, "missing 'service' field")
        if not controls:
            return self.refuse(
                packet,
                "missing 'controls' list",
                alternative="Provide one or more control identifiers to retest.",
            )
        if not isinstance(controls, list):
            return self.refuse(packet, "'controls' must be a list of identifiers")
        retests = [
            {
                "control": str(c),
                "command": (
                    f"brage run triage --task "
                    f"'{{\"control\":\"{c}\",\"service\":\"{service}\"}}' --dry-run"
                ),
                "evidence": ["pre/post state diff", "owner sign-off"],
            }
            for c in controls
        ]
        return self.ok(
            packet,
            {
                "retake_plan": {
                    "service": service,
                    "retests": retests,
                    "approval_gates": ["case-owner"],
                    "safety_notes": [
                        "Retests are dry-run by default; live re-validation requires fresh approval.",
                    ],
                }
            },
        )
