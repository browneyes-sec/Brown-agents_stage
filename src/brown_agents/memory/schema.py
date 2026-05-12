"""Pydantic models for the memory layer. Pydantic is optional at runtime.

If pydantic is unavailable (e.g. minimal CI install), we fall back to a small
dataclass-equivalent so static syntax/validation works without the dep.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

Classification = Literal["public", "internal", "restricted"]
TLP = Literal["white", "green", "amber", "red"]

CANONICAL_PURPOSES: tuple[str, ...] = (
    "threat_intel",
    "prior_hunts",
    "hunt_findings",
    "detection_library",
    "case_history",
    "reports",
    "engagement_scope",
    "engagement_plans",
    "audit",
)

DEFAULT_RETENTION_DAYS: dict[str, int] = {
    "threat_intel": 365,
    "prior_hunts": 365,
    "hunt_findings": 730,
    "detection_library": 1825,
    "case_history": 1095,
    "reports": 1095,
    "engagement_scope": 90,
    "engagement_plans": 365,
    "audit": 1825,
}


@dataclass
class MemoryMetadata:
    source: str
    classification: Classification
    tlp: TLP
    created_at: datetime
    case_id: str | None = None
    agent: str | None = None
    retention_days: int | None = None
    tags: list[str] = field(default_factory=list)
    schema_version: int = 1

    def to_chroma(self) -> dict[str, Any]:
        """Chroma metadata must be flat primitive types."""
        return {
            "source": self.source,
            "classification": self.classification,
            "tlp": self.tlp,
            "created_at": self.created_at.astimezone(UTC).isoformat(),
            "case_id": self.case_id or "",
            "agent": self.agent or "",
            "retention_days": self.retention_days if self.retention_days is not None else -1,
            "tags": ",".join(self.tags),
            "schema_version": self.schema_version,
        }


@dataclass
class MemoryRecord:
    id: str
    text: str
    metadata: MemoryMetadata
    score: float | None = None


@dataclass
class MemoryWrite:
    collection: str
    id: str
    text: str
    metadata: MemoryMetadata


@dataclass
class MemoryQuery:
    collection: str
    query_text: str | None = None
    where: dict[str, Any] | None = None
    k: int = 5
    max_classification: Classification = "internal"
    max_tlp: TLP = "amber"


_CLASSIFICATION_ORDER: dict[str, int] = {"public": 0, "internal": 1, "restricted": 2}
_TLP_ORDER: dict[str, int] = {"white": 0, "green": 1, "amber": 2, "red": 3}


def classification_le(a: Classification, b: Classification) -> bool:
    return _CLASSIFICATION_ORDER[a] <= _CLASSIFICATION_ORDER[b]


def tlp_le(a: TLP, b: TLP) -> bool:
    return _TLP_ORDER[a] <= _TLP_ORDER[b]


def validate_metadata(meta: MemoryMetadata) -> None:
    """Raise ValueError on schema violations. Centralized so writes/reads share rules."""
    if meta.classification not in ("public", "internal", "restricted"):
        raise ValueError(f"invalid classification: {meta.classification}")
    if meta.tlp not in ("white", "green", "amber", "red"):
        raise ValueError(f"invalid tlp: {meta.tlp}")
    if not meta.source:
        raise ValueError("source is required")
    if meta.tlp == "red" and meta.classification != "restricted":
        raise ValueError("tlp=red requires classification=restricted")
    if meta.retention_days is not None and meta.retention_days < 0:
        raise ValueError("retention_days must be >= 0")
