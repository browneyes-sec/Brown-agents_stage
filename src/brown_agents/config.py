"""Central configuration. Loaded from environment / .env."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


def _env(name: str, default: str | None = None) -> str | None:
    val = os.environ.get(name)
    if val is None or val == "":
        return default
    return val


def _env_list(name: str, default: list[str] | None = None) -> list[str]:
    raw = _env(name)
    if raw is None:
        return list(default or [])
    return [item.strip() for item in raw.split(",") if item.strip()]


def _env_int(name: str, default: int) -> int:
    raw = _env(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


Env = Literal["dev", "staging", "prod"]


@dataclass(frozen=True)
class OpenRouterConfig:
    api_key: str | None
    base_url: str
    default_model: str
    fallback_models: list[str]
    http_referer: str | None
    x_title: str | None

    @property
    def available(self) -> bool:
        return bool(self.api_key)


@dataclass(frozen=True)
class OpenClawConfig:
    endpoint: str | None
    api_key: str | None
    default_model: str

    @property
    def available(self) -> bool:
        return bool(self.endpoint and self.api_key)


@dataclass(frozen=True)
class ChromaConfig:
    persist_dir: Path | None
    host: str | None
    port: int | None
    embedding_model: str

    @property
    def mode(self) -> Literal["persistent", "http", "memory"]:
        if self.host and self.port:
            return "http"
        if self.persist_dir:
            return "persistent"
        return "memory"


@dataclass(frozen=True)
class LLMRuntimeConfig:
    request_timeout_s: int
    max_retries: int


@dataclass(frozen=True)
class GovernanceConfig:
    redteam_scope_file: Path | None
    audit_log_path: Path


@dataclass(frozen=True)
class Settings:
    env: Env
    tenant: str
    openrouter: OpenRouterConfig
    openclaw: OpenClawConfig
    chroma: ChromaConfig
    llm_runtime: LLMRuntimeConfig
    governance: GovernanceConfig
    manifests_dir: Path = field(default_factory=lambda: Path(__file__).parent / "manifests")


def load_settings() -> Settings:
    env_val = _env("BROWN_AGENTS_ENV", "dev") or "dev"
    if env_val not in ("dev", "staging", "prod"):
        env_val = "dev"

    openrouter = OpenRouterConfig(
        api_key=_env("OPENROUTER_API_KEY"),
        base_url=_env("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1") or "",
        default_model=_env("OPENROUTER_DEFAULT_MODEL", "anthropic/claude-opus-4") or "",
        fallback_models=_env_list("OPENROUTER_FALLBACK_MODELS"),
        http_referer=_env("OPENROUTER_HTTP_REFERER"),
        x_title=_env("OPENROUTER_X_TITLE"),
    )

    openclaw = OpenClawConfig(
        endpoint=_env("OPENCLAW_ENDPOINT"),
        api_key=_env("OPENCLAW_API_KEY"),
        default_model=_env("OPENCLAW_DEFAULT_MODEL", "claude-opus-4") or "",
    )

    chroma_persist = _env("CHROMA_PERSIST_DIR")
    chroma_host = _env("CHROMA_HOST")
    chroma_port_raw = _env("CHROMA_PORT")
    chroma = ChromaConfig(
        persist_dir=Path(chroma_persist) if chroma_persist else None,
        host=chroma_host,
        port=int(chroma_port_raw) if chroma_port_raw else None,
        embedding_model=_env("BROWN_AGENTS_EMBEDDING_MODEL", "all-MiniLM-L6-v2") or "",
    )

    llm_runtime = LLMRuntimeConfig(
        request_timeout_s=_env_int("LLM_REQUEST_TIMEOUT_S", 60),
        max_retries=_env_int("LLM_MAX_RETRIES", 2),
    )

    governance = GovernanceConfig(
        redteam_scope_file=Path(_env("REDTEAM_SCOPE_FILE")) if _env("REDTEAM_SCOPE_FILE") else None,
        audit_log_path=Path(_env("AUDIT_LOG_PATH", "./audit.log") or "./audit.log"),
    )

    return Settings(
        env=env_val,  # type: ignore[arg-type]
        tenant=_env("BROWN_AGENTS_TENANT", "default") or "default",
        openrouter=openrouter,
        openclaw=openclaw,
        chroma=chroma,
        llm_runtime=llm_runtime,
        governance=governance,
    )
