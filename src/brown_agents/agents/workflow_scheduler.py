"""workflow_scheduler agent: plan recurring agent workflows (no registration)."""
from __future__ import annotations

from .base import AgentResult, BaseAgent, ContextPacket


def _looks_like_cron(expr: str) -> bool:
    parts = expr.split()
    if len(parts) != 5:
        return False
    return all(
        p.replace("*", "").replace("/", "").replace(",", "").replace("-", "").isdigit() or p == "*"
        for p in parts
    )


class WorkflowScheduler(BaseAgent):
    name = "workflow_scheduler"
    role = "Plan recurring agent workflows; never register schedules."
    safety_profile = "defensive"
    allowed_tools = ["scope_validate", "manifest_dump"]
    memory_collections = ["case_history", "reports"]

    def run(self, packet: ContextPacket) -> AgentResult:
        payload = packet.task.payload
        agent = payload.get("agent")
        cron = payload.get("cron", "0 6 * * *")  # default daily 06:00 local
        if not agent:
            return self.refuse(packet, "missing 'agent' / suite name")
        if not _looks_like_cron(cron):
            return self.refuse(packet, f"invalid cron expression: {cron}")
        descriptor = {
            "cron": cron,
            "target": agent,
            "dry_run": True,
            "command": f"brage run {agent} --dry-run",
            "install_hint": (
                "Operator owns scheduling. Paste this descriptor into your "
                "controlled scheduler (cron / systemd timer / k8s CronJob). "
                "Brown-agents NEVER registers schedules itself."
            ),
        }
        return self.ok(
            packet,
            {
                "descriptor": descriptor,
                "approval_gates": ["case-owner", "platform-owner"],
                "safety_notes": [
                    "All recurring runs default to --dry-run.",
                    "Live runs require a fresh approval per cycle.",
                ],
            },
        )
