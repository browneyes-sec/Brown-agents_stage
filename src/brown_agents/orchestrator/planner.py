"""Local planner: simple deterministic decomposition used when OpenClaw is unavailable."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..agents.base import AgentTask


@dataclass
class PlanStep:
    agent: str
    task: AgentTask


@dataclass
class Plan:
    steps: list[PlanStep] = field(default_factory=list)


class LocalPlanner:
    """Maps a high-level task description to a small chain of agents.

    This is intentionally conservative and rule-based so it remains predictable and
    auditable without an LLM in the loop. OpenClaw replaces it when available.
    """

    def plan(self, *, task_kind: str, payload: dict[str, Any], case_id: str | None) -> Plan:
        steps: list[PlanStep] = []

        if task_kind == "hunt":
            steps.append(
                PlanStep(
                    agent="threat_hunter",
                    task=AgentTask(
                        kind="hunt",
                        payload=payload,
                        case_id=case_id,
                        technique_ids=list(payload.get("technique_ids", [])),
                    ),
                )
            )
            if payload.get("emit_report"):
                steps.append(
                    PlanStep(
                        agent="report_writer",
                        task=AgentTask(
                            kind="report",
                            payload={
                                "audience": payload.get("audience", "soc"),
                                "summary": payload.get("summary", ""),
                                "findings": payload.get("findings", []),
                            },
                            case_id=case_id,
                        ),
                    )
                )
        elif task_kind == "detect":
            steps.append(
                PlanStep(
                    agent="detection_engineer",
                    task=AgentTask(
                        kind="detect",
                        payload=payload,
                        case_id=case_id,
                        technique_ids=list(payload.get("technique_ids", [])),
                    ),
                )
            )
        elif task_kind == "triage":
            steps.append(
                PlanStep(
                    agent="incident_triage",
                    task=AgentTask(kind="triage", payload=payload, case_id=case_id),
                )
            )
        elif task_kind == "report":
            steps.append(
                PlanStep(
                    agent="report_writer",
                    task=AgentTask(kind="report", payload=payload, case_id=case_id),
                )
            )
        elif task_kind == "purple":
            steps.append(
                PlanStep(
                    agent="purple_operator",
                    task=AgentTask(
                        kind="purple",
                        payload=payload,
                        case_id=case_id,
                        technique_ids=list(payload.get("technique_ids", [])),
                    ),
                )
            )
            steps.append(
                PlanStep(
                    agent="adversary_emulator",
                    task=AgentTask(
                        kind="purple",
                        payload=payload,
                        case_id=case_id,
                        technique_ids=list(payload.get("technique_ids", [])),
                    ),
                )
            )
        elif task_kind == "ckc":
            steps.append(
                PlanStep(
                    agent="kill_chain_analyst",
                    task=AgentTask(kind="ckc", payload=payload, case_id=case_id),
                )
            )
        elif task_kind == "audit":
            steps.append(
                PlanStep(
                    agent="audit_writer",
                    task=AgentTask(kind="audit", payload=payload, case_id=case_id),
                )
            )
        elif task_kind == "notify":
            steps.append(
                PlanStep(
                    agent="notification_coordinator",
                    task=AgentTask(kind="notify", payload=payload, case_id=case_id),
                )
            )
        elif task_kind == "schedule":
            steps.append(
                PlanStep(
                    agent="workflow_scheduler",
                    task=AgentTask(kind="schedule", payload=payload, case_id=case_id),
                )
            )
        elif task_kind == "reassess":
            steps.append(
                PlanStep(
                    agent="reassessment_planner",
                    task=AgentTask(kind="reassess", payload=payload, case_id=case_id),
                )
            )
        elif task_kind == "retake":
            steps.append(
                PlanStep(
                    agent="retake_planner",
                    task=AgentTask(kind="retake", payload=payload, case_id=case_id),
                )
            )
        else:
            steps.append(
                PlanStep(
                    agent="memory_retriever",
                    task=AgentTask(kind="memory", payload=payload, case_id=case_id),
                )
            )

        return Plan(steps=steps)
