"""Management-layer tools: scope validation, manifest dump, audit query, memory query.

These wrap the existing library functions in the tool protocol so they are
composable, MCP-exposable, and listable through `brage tools list`.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..dtp.schema import DTPTaskPacket
from .base import BaseTool, ToolPlan


class ScopeValidateTool(BaseTool):
    name = "scope_validate"
    category = "management"
    description = "Validate a RedTeamScope YAML for expiry and always-blocked TTP leaks."
    safety_class = "passive"

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        path = params.get("path", "config/scope.example.yaml")
        return ToolPlan(
            commands=[f"brage tools plan scope_validate --target {path}"],
            rationale="Re-validate a scope before authorizing any active probe.",
            safety_notes=[
                "Refuses if scope has expired or contains always-blocked TTPs in allowed list.",
            ],
        )

    def invoke(self, params: dict[str, Any], packet: DTPTaskPacket):  # type: ignore[override]
        from datetime import UTC, datetime

        from ..governance.scope import ALWAYS_BLOCKED_TTPS, load_scope_from_file

        path = params.get("path") or params.get("target") or "config/scope.example.yaml"
        result_plan = self.plan(params, packet)
        try:
            scope = load_scope_from_file(Path(path))
        except Exception as e:
            return self._refused(reason=f"scope load failed: {e}", plan=result_plan)

        now = datetime.now(UTC)
        leaks = sorted(set(scope.allowed_ttps) & ALWAYS_BLOCKED_TTPS)
        expired = now > scope.expires_at
        from .base import ToolResult

        return ToolResult(
            name=self.name,
            status="ok" if not expired and not leaks else "refused",
            plan=result_plan,
            output={
                "engagement_id": scope.engagement_id,
                "expired": expired,
                "expires_at": scope.expires_at.astimezone(UTC).isoformat(),
                "always_blocked_in_allowed": leaks,
                "in_scope_count": len(scope.in_scope),
                "allowed_ttps": list(scope.allowed_ttps),
            },
            reason=(
                "scope expired"
                if expired
                else (f"always-blocked TTPs in allowed_ttps: {leaks}" if leaks else None)
            ),
            safety_class=self.safety_class,
        )

    def _refused(self, *, reason: str, plan: ToolPlan):
        from .base import ToolResult

        return ToolResult(
            name=self.name,
            status="refused",
            plan=plan,
            reason=reason,
            safety_class=self.safety_class,
        )


class ManifestDumpTool(BaseTool):
    name = "manifest_dump"
    category = "management"
    description = "Dump all agent manifests as JSON."
    safety_class = "passive"

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        return ToolPlan(
            commands=["brage agents list --json"],
            rationale="Inspect agents and their manifest-declared tools.",
        )

    def invoke(self, params: dict[str, Any], packet: DTPTaskPacket):  # type: ignore[override]
        from ..agents.manifest import load_all_manifests
        from ..config import load_settings
        from .base import ToolResult

        settings = load_settings()
        manifests = load_all_manifests(settings.manifests_dir)
        out = {
            name: {
                "role": m.role,
                "description": m.description,
                "safety_profile": m.safety_profile,
                "allowed_tools": m.allowed_tools,
                "memory_collections": m.memory_collections,
            }
            for name, m in manifests.items()
        }
        return ToolResult(
            name=self.name,
            status="ok",
            plan=self.plan(params, packet),
            output=out,
            safety_class=self.safety_class,
        )


class AuditTailTool(BaseTool):
    name = "audit_tail"
    category = "management"
    description = "Filter and return the most recent audit events."
    safety_class = "passive"

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        return ToolPlan(
            commands=["brage tools plan audit_tail --target ./audit.log"],
            rationale="Inspect recent audit events for a trace id or event filter.",
        )

    def invoke(self, params: dict[str, Any], packet: DTPTaskPacket):  # type: ignore[override]
        from ..config import load_settings
        from .base import ToolResult

        path_str = params.get("path") or params.get("target")
        settings = load_settings()
        path = Path(path_str) if path_str else settings.governance.audit_log_path
        limit = int(params.get("limit", 25))
        event = params.get("event")
        trace = params.get("trace")
        results: list[dict] = []
        if path.exists():
            with path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        ev = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if event and ev.get("event") != event:
                        continue
                    if trace and ev.get("trace_id") != trace:
                        continue
                    results.append(ev)
        results = results[-limit:]
        return ToolResult(
            name=self.name,
            status="ok",
            plan=self.plan(params, packet),
            output={"events": results, "count": len(results), "path": str(path)},
            safety_class=self.safety_class,
        )


class MemoryQueryTool(BaseTool):
    name = "memory_query"
    category = "memory"
    description = "Read-only query into a ChromaDB collection (audited)."
    safety_class = "passive"

    def plan(self, params: dict[str, Any], packet: DTPTaskPacket) -> ToolPlan:
        return ToolPlan(
            commands=[
                "brage run memory_retriever --task '{\"op\":\"query\",\"collection\":\"threat_intel\"}'",
            ],
            rationale="Pull prior intel/findings to enrich the current task.",
            safety_notes=[
                "Classification/TLP filtering enforced by the memory layer.",
            ],
        )
