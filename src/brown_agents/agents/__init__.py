"""Agent implementations and registry."""
from __future__ import annotations

from .base import AgentResult, AgentTask, BaseAgent, ContextPacket
from .detection_engineer import DetectionEngineer
from .incident_triage import IncidentTriage
from .memory_retriever import MemoryRetriever
from .report_writer import ReportWriter
from .threat_hunter import ThreatHunter

AGENT_REGISTRY: dict[str, type[BaseAgent]] = {
    "threat_hunter": ThreatHunter,
    "detection_engineer": DetectionEngineer,
    "incident_triage": IncidentTriage,
    "report_writer": ReportWriter,
    "memory_retriever": MemoryRetriever,
}

__all__ = [
    "AGENT_REGISTRY",
    "AgentResult",
    "AgentTask",
    "BaseAgent",
    "ContextPacket",
    "DetectionEngineer",
    "IncidentTriage",
    "MemoryRetriever",
    "ReportWriter",
    "ThreatHunter",
]
