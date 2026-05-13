"""Tool registry. Discoverable, deterministic, composable."""
from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass, field

from .base import BaseTool

logger = logging.getLogger(__name__)


@dataclass
class ToolRegistry:
    """In-memory registry of tools.

    Tools are addressed by name. The registry is intentionally simple so it
    can be exposed via MCP without bringing in a heavier dependency.
    """

    _tools: dict[str, BaseTool] = field(default_factory=dict)

    def register(self, tool: BaseTool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"tool '{tool.name}' already registered")
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return sorted(self._tools.keys())

    def by_category(self, category: str) -> list[BaseTool]:
        return [t for t in self._tools.values() if t.category == category]

    def describe_all(self) -> list[dict]:
        return [t.describe() for t in sorted(self._tools.values(), key=lambda x: x.name)]

    def __contains__(self, name: object) -> bool:
        return isinstance(name, str) and name in self._tools

    def __iter__(self) -> Iterable[BaseTool]:
        return iter(self._tools.values())

    def __len__(self) -> int:
        return len(self._tools)


_DEFAULT: ToolRegistry | None = None


def default_registry() -> ToolRegistry:
    """Module-level registry populated with the shipped tool set."""
    global _DEFAULT
    if _DEFAULT is None:
        _DEFAULT = ToolRegistry()
        register_default_tools(_DEFAULT)
    return _DEFAULT


def register_default_tools(reg: ToolRegistry) -> None:
    """Register the shipped tool set. Idempotent-ish: raises on duplicates."""
    # Late import to avoid cycles.
    from .management import AuditTailTool, ManifestDumpTool, MemoryQueryTool, ScopeValidateTool
    from .osint import (
        AttackLookupTool,
        BuiltWithLookupTool,
        CensysLookupTool,
        CveLookupTool,
        HibpCheckTool,
        SecurityTrailsLookupTool,
        ShodanLookupTool,
        SpiderFootScanTool,
        TheHarvesterTool,
        VirusTotalLookupTool,
        WhoisLookupTool,
    )
    from .validation import (
        FfufPlannerTool,
        NiktoBaselineTool,
        NmapPlannerTool,
        SqlmapPlannerTool,
        ZapBaselineTool,
    )

    for tool in (
        # passive OSINT
        AttackLookupTool(),
        TheHarvesterTool(),
        SpiderFootScanTool(),
        ShodanLookupTool(),
        CensysLookupTool(),
        SecurityTrailsLookupTool(),
        BuiltWithLookupTool(),
        WhoisLookupTool(),
        VirusTotalLookupTool(),
        HibpCheckTool(),
        CveLookupTool(),
        # active dry-run / authorized
        NmapPlannerTool(),
        ZapBaselineTool(),
        NiktoBaselineTool(),
        FfufPlannerTool(),
        SqlmapPlannerTool(),
        # management
        ScopeValidateTool(),
        ManifestDumpTool(),
        AuditTailTool(),
        MemoryQueryTool(),
    ):
        reg.register(tool)
