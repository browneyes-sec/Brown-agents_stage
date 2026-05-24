"""audit_writer agent: assemble a defensive audit blueprint."""
from __future__ import annotations

from .base import AgentResult, BaseAgent, ContextPacket


class AuditWriter(BaseAgent):
    name = "audit_writer"
    role = "Assemble defensive audit blueprints for PDF/markdown rendering."
    safety_profile = "defensive"
    allowed_tools = ["memory_query", "audit_tail"]
    memory_collections = ["case_history", "hunt_findings", "detection_library", "reports"]

    def run(self, packet: ContextPacket) -> AgentResult:
        payload = packet.task.payload
        title = payload.get("title", "Defensive Audit Report")
        case_id = packet.task.case_id or payload.get("case_id", "unspecified")
        audience = (payload.get("audience") or "audit").lower()

        sections = [
            {"id": "title-page", "fields": ["title", "case_id", "audience", "classification", "tlp"]},
            {"id": "executive-summary", "fields": ["summary", "risk-rating"]},
            {"id": "scope", "fields": ["in_scope_assets", "out_of_scope", "approvals"]},
            {"id": "ckc-mapping", "fields": ["phases", "phase_findings", "detection_gaps"]},
            {"id": "findings", "fields": ["finding_id", "severity", "evidence", "owner"]},
            {"id": "recommendations", "fields": ["control", "rationale", "owner", "due_date"]},
            {"id": "reassessment-schedule", "fields": ["next_review_at", "scope_ref"]},
            {"id": "appendix", "fields": ["audit_trail", "references", "tool_versions"]},
        ]
        blueprint = {
            "title": title,
            "audience": audience,
            "case_id": case_id,
            "classification": packet.classification,
            "tlp": packet.tlp,
            "sections": sections,
            "render_targets": ["markdown", "pdf"],
            "safety_notes": [
                "Redact PII / credentials in every render path.",
                "TLP must propagate to footer of every page.",
                "Rendering itself happens out-of-band (operator's PDF toolchain).",
            ],
        }
        return self.ok(packet, {"audit_blueprint": blueprint})
