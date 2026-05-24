"""Agent implementations and registry."""
from __future__ import annotations

from .adversary_emulator import AdversaryEmulator
from .audit_writer import AuditWriter
from .base import AgentResult, AgentTask, BaseAgent, ContextPacket
from .detection_engineer import DetectionEngineer
from .incident_triage import IncidentTriage
from .kill_chain_analyst import KillChainAnalyst
from .memory_retriever import MemoryRetriever
from .notification_coordinator import NotificationCoordinator
from .purple_operator import PurpleOperator
from .reassessment_planner import ReassessmentPlanner
from .report_writer import ReportWriter
from .retake_planner import RetakePlanner
from .threat_hunter import ThreatHunter
from .workflow_scheduler import WorkflowScheduler

AGENT_REGISTRY: dict[str, type[BaseAgent]] = {
    "threat_hunter": ThreatHunter,
    "detection_engineer": DetectionEngineer,
    "incident_triage": IncidentTriage,
    "report_writer": ReportWriter,
    "memory_retriever": MemoryRetriever,
    "purple_operator": PurpleOperator,
    "adversary_emulator": AdversaryEmulator,
    "kill_chain_analyst": KillChainAnalyst,
    "audit_writer": AuditWriter,
    "notification_coordinator": NotificationCoordinator,
    "workflow_scheduler": WorkflowScheduler,
    "reassessment_planner": ReassessmentPlanner,
    "retake_planner": RetakePlanner,
}

__all__ = [
    "AGENT_REGISTRY",
    "AdversaryEmulator",
    "AgentResult",
    "AgentTask",
    "AuditWriter",
    "BaseAgent",
    "ContextPacket",
    "DetectionEngineer",
    "IncidentTriage",
    "KillChainAnalyst",
    "MemoryRetriever",
    "NotificationCoordinator",
    "PurpleOperator",
    "ReassessmentPlanner",
    "ReportWriter",
    "RetakePlanner",
    "ThreatHunter",
    "WorkflowScheduler",
]
