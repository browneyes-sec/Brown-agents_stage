"""reassessment_planner agent: plan a periodic system reassessment."""
from __future__ import annotations

from .base import AgentResult, BaseAgent, ContextPacket


class ReassessmentPlanner(BaseAgent):
    name = "reassessment_planner"
    role = "Plan periodic reassessments (delta vs. prior findings)."
    safety_profile = "defensive"
    allowed_tools = ["memory_query", "scope_validate"]
    memory_collections = ["case_history", "reports", "hunt_findings"]

    def run(self, packet: ContextPacket) -> AgentResult:
        payload = packet.task.payload
        system = payload.get("system", "unspecified-system")
        case_id = packet.task.case_id or payload.get("case_id", "unspecified")
        cadence_days = int(payload.get("cadence_days", 90))
        if cadence_days < 7:
            return self.refuse(
                packet,
                f"cadence_days={cadence_days} too aggressive",
                alternative="Use a minimum 7-day cadence; weekly is the floor for reassessments.",
            )
        plan = {
            "system": system,
            "case_id": case_id,
            "cadence_days": cadence_days,
            "steps": [
                {"step": "scope-revalidate", "command": "brage tools plan scope_validate --target config/scope.example.yaml"},
                {"step": "memory-diff", "command": f"brage run memory_retriever --task '{{\"case_id\":\"{case_id}\"}}'"},
                {"step": "passive-osint", "command": f"brage run osint --task '{{\"target\":\"{system}\"}}' --dry-run"},
                {"step": "detection-revalidate", "command": "brage run triage --dry-run"},
                {"step": "audit-report", "command": "brage skills run report.pdf.audit"},
            ],
            "approval_gates": ["case-owner", "audit-lead"],
        }
        return self.ok(packet, {"reassessment_plan": plan})
