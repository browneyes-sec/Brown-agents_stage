"""notification_coordinator agent: plan outbound notifications (no delivery)."""
from __future__ import annotations

from .base import AgentResult, BaseAgent, ContextPacket

_VALID_CHANNELS = {"email", "ticket", "chat"}


class NotificationCoordinator(BaseAgent):
    name = "notification_coordinator"
    role = "Plan stakeholder notifications; never deliver from this process."
    safety_profile = "defensive"
    allowed_tools = ["memory_query"]
    memory_collections = ["case_history", "reports"]

    def run(self, packet: ContextPacket) -> AgentResult:
        payload = packet.task.payload
        channel = (payload.get("channel") or "email").lower()
        if channel not in _VALID_CHANNELS:
            return self.refuse(packet, f"unsupported channel {channel}")

        raw_to = str(payload.get("to", "")).strip()
        if not raw_to:
            return self.refuse(packet, "missing recipient(s)")

        recipients = [r.strip() for r in raw_to.split(",") if r.strip()]
        unsafe = [r for r in recipients if "*" in r or (channel == "email" and "@" not in r)]
        if unsafe:
            return self.refuse(
                packet,
                f"unsafe recipients refused: {unsafe}",
                alternative="Provide explicit, non-wildcard addresses.",
            )

        envelope = {
            "channel": channel,
            "to": recipients,
            "subject": payload.get("subject", "Brown-agents notification"),
            "body": payload.get("body", "(body not supplied)"),
            "classification": packet.classification,
            "tlp": packet.tlp,
            "case_id": packet.task.case_id,
        }
        return self.ok(
            packet,
            {
                "envelope": envelope,
                "delivery": "PLANNED — operator must hand this envelope to their MTA / ticket / chat bridge.",
                "blocked_actions": [
                    "auto-send",
                    "wildcard distribution",
                    "include credentials or unredacted PII",
                ],
            },
        )
