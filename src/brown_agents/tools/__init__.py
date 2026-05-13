"""Composable tool layer.

Tools are the smallest unit of action in the framework. They wrap probes,
OSINT lookups, MCP calls, and management-layer operations behind a stable
LangChain-style protocol so they can be composed by agents and listed by the
CLI.

Every tool MUST:
  * declare a `safety_class` (`passive`, `active_dry_run`, `active_authorized`)
  * default to a dry-run plan; never execute live commands unless explicitly
    asked AND the DTP packet carries an authorized scope reference + approval
  * return a serializable `ToolResult` (plan, classification, sources)

Active tools require a valid `RedTeamScope` token to switch from `dry_run` to
`authorized` execution. The tools in this package never spawn subprocesses or
make network requests on their own; they emit *plans* (commands + flags +
safety classification + rationale) that humans review before acting.
"""
from __future__ import annotations

from .base import (
    SAFETY_CLASSES,
    BaseTool,
    ToolCategory,
    ToolPlan,
    ToolResult,
    ToolSafetyClass,
)
from .registry import (
    ToolRegistry,
    default_registry,
    register_default_tools,
)

__all__ = [
    "SAFETY_CLASSES",
    "BaseTool",
    "ToolCategory",
    "ToolPlan",
    "ToolRegistry",
    "ToolResult",
    "ToolSafetyClass",
    "default_registry",
    "register_default_tools",
]
