"""MCP manifest builder.

Renders agents, tools, and the DTP schema as an MCP-compatible JSON manifest
without depending on the MCP SDK. Compatible with `mcp.tools/list` semantics.
"""
from __future__ import annotations

import json
from typing import Any

from ..agents import AGENT_REGISTRY
from ..agents.manifest import load_all_manifests
from ..config import load_settings
from ..dtp.schema import ALWAYS_DRY_RUN_KINDS, DTP_SCHEMA_VERSION
from ..tools.registry import ToolRegistry, default_registry

MCP_PROTOCOL_VERSION = "0.1.0-brage"


def build_manifest(
    *,
    registry: ToolRegistry | None = None,
    server_name: str = "brown-agents",
    server_version: str | None = None,
) -> dict[str, Any]:
    """Build the MCP manifest dict.

    The shape is intentionally close to MCP's tool-discovery payload but
    additionally carries the DTP schema version and per-tool safety class so
    a client can refuse to execute active tools without scope.
    """
    from .. import __version__

    reg = registry or default_registry()
    settings = load_settings()
    manifests = load_all_manifests(settings.manifests_dir)

    tools = []
    for tool in sorted(reg, key=lambda t: t.name):
        tools.append(
            {
                "name": tool.name,
                "description": tool.description,
                "category": tool.category,
                "safety_class": tool.safety_class,
                "requires_scope": tool.requires_scope,
                "references": list(tool.references),
                "inputSchema": _input_schema_for(tool),
            }
        )

    agents = []
    for name, cls in sorted(AGENT_REGISTRY.items()):
        manifest = manifests.get(name)
        agents.append(
            {
                "name": name,
                "role": manifest.role if manifest else cls.role,
                "description": manifest.description if manifest else "",
                "safety_profile": (manifest.safety_profile if manifest else cls.safety_profile),
                "allowed_tools": list(manifest.allowed_tools) if manifest else list(cls.allowed_tools),
                "memory_collections": list(manifest.memory_collections)
                if manifest
                else list(cls.memory_collections),
            }
        )

    return {
        "protocol": "mcp",
        "protocol_version": MCP_PROTOCOL_VERSION,
        "server": {
            "name": server_name,
            "version": server_version or __version__,
            "vendor": "Brown-agents_stage",
            "transports": ["stdio"],
        },
        "dtp": {
            "schema_version": DTP_SCHEMA_VERSION,
            "always_dry_run_kinds": sorted(ALWAYS_DRY_RUN_KINDS),
        },
        "tools": tools,
        "agents": agents,
        "operations": ["osint", "validation", "triage"],
        "safety": {
            "always_blocked_ttps": [
                "T1486",
                "T1485",
                "T1561",
                "T1565",
                "T1491",
                "T1490",
            ],
            "redteam_scoped_requires": [
                "REDTEAM_SCOPE_FILE",
                "second-approver gate",
            ],
        },
    }


def _input_schema_for(tool) -> dict[str, Any]:
    """Best-effort JSON-schema for tool inputs.

    Tools accept free-form params dicts; we expose the common keys to help
    MCP hosts construct sensible UIs without locking us into a strict schema.
    """
    base = {
        "type": "object",
        "properties": {
            "target": {"type": "string", "description": "Target host/URL/IOC/CIDR."},
            "path": {"type": "string", "description": "File path (for validators)."},
            "technique": {"type": "string", "description": "ATT&CK technique id."},
            "rate": {"type": "string", "description": "Rate/throttle hint."},
        },
        "additionalProperties": True,
    }
    if tool.category == "osint":
        base["properties"]["domain"] = {"type": "string"}
        base["properties"]["ioc"] = {"type": "string"}
    if tool.category == "validation":
        base["properties"]["url"] = {"type": "string"}
        base["properties"]["ports"] = {"type": "string"}
    return base


def manifest_to_json(manifest: dict[str, Any]) -> str:
    return json.dumps(manifest, indent=2, sort_keys=True)
