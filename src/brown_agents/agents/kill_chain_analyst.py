"""kill_chain_analyst agent: map findings/operations onto the 8-phase CKC."""
from __future__ import annotations

from ..killchain.engine import list_phases, map_operation, plan_for
from .base import AgentResult, BaseAgent, ContextPacket


class KillChainAnalyst(BaseAgent):
    name = "kill_chain_analyst"
    role = "Map findings and operations onto the Cyber Kill Chain (defensive)."
    safety_profile = "defensive"
    allowed_tools = ["attack_lookup", "memory_query"]
    memory_collections = ["threat_intel", "case_history", "hunt_findings"]

    def run(self, packet: ContextPacket) -> AgentResult:
        payload = packet.task.payload
        operation = payload.get("operation")
        phase = payload.get("phase", "all")
        target = payload.get("target", "lab-target")

        try:
            ckc_plan = plan_for(phase=phase, target=target, scope_path=payload.get("scope"))
        except ValueError as e:
            return self.refuse(packet, str(e))

        result: dict = {
            "model": ckc_plan["model"],
            "target": target,
            "phase_count": ckc_plan["phase_count"],
            "phases": ckc_plan["phases"],
            "approval_gates": ckc_plan["approval_gates"],
            "blocked_actions": ckc_plan["blocked_actions"],
            "safety_notes": ckc_plan["safety_notes"],
            "references": ckc_plan["references"],
        }
        if operation:
            try:
                result["operation_mapping"] = map_operation(operation)
            except ValueError as e:
                return self.refuse(packet, str(e))
        else:
            # Provide a high-level inventory if no operation specified.
            result["phase_inventory"] = [
                {"phase": p["phase"], "title": p["title"], "safety_class": p["safety_class"]}
                for p in list_phases()
            ]
        return self.ok(packet, result)
