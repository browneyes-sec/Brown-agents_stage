"""Load YAML agent manifests and apply them to agent classes."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..errors import ManifestError


@dataclass
class AgentManifest:
    name: str
    role: str
    description: str
    safety_profile: str
    allowed_tools: list[str] = field(default_factory=list)
    memory_collections: list[str] = field(default_factory=list)
    model_preference: list[str] = field(default_factory=list)
    prompt_template_path: str | None = None


def load_manifest(path: Path | str) -> AgentManifest:
    p = Path(path)
    if not p.exists():
        raise ManifestError(f"manifest not found: {p}")
    try:
        import yaml  # type: ignore
    except ImportError as e:
        raise ManifestError("PyYAML required to load manifests") from e
    data: dict[str, Any] = yaml.safe_load(p.read_text()) or {}
    return _from_dict(data, source=str(p))


def _from_dict(data: dict[str, Any], *, source: str) -> AgentManifest:
    required = ("name", "role", "safety_profile")
    for k in required:
        if k not in data:
            raise ManifestError(f"{source}: missing required field {k}")
    sp = data["safety_profile"]
    if sp not in ("defensive", "redteam-scoped"):
        raise ManifestError(f"{source}: invalid safety_profile {sp}")
    return AgentManifest(
        name=str(data["name"]),
        role=str(data["role"]),
        description=str(data.get("description", "")),
        safety_profile=sp,
        allowed_tools=list(data.get("allowed_tools") or []),
        memory_collections=list(data.get("memory_collections") or []),
        model_preference=list(data.get("model_preference") or []),
        prompt_template_path=data.get("prompt_template_path"),
    )


def load_all_manifests(directory: Path | str) -> dict[str, AgentManifest]:
    d = Path(directory)
    if not d.exists() or not d.is_dir():
        raise ManifestError(f"manifests directory not found: {d}")
    out: dict[str, AgentManifest] = {}
    for p in sorted(d.glob("*.yaml")):
        m = load_manifest(p)
        if m.name in out:
            raise ManifestError(f"duplicate manifest name: {m.name}")
        out[m.name] = m
    return out
