"""LLMProvider protocol, request/response models, and ProviderRouter."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from ..errors import ProviderError, ProviderUnavailable

logger = logging.getLogger(__name__)

Role = Literal["system", "user", "assistant", "tool"]
ResponseFormat = Literal["text", "json"]


@dataclass
class ChatMessage:
    role: Role
    content: str
    name: str | None = None
    tool_call_id: str | None = None


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]


@dataclass
class ProviderCapabilities:
    available: bool
    supports_tools: bool
    supports_json_mode: bool
    max_context_tokens: int
    cost_tier: Literal["low", "medium", "high"]
    priority_tier: int  # lower is preferred


@dataclass
class LLMResponse:
    text: str
    model: str
    provider: str
    finish_reason: str
    usage: dict[str, int] = field(default_factory=dict)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)


class LLMProvider(Protocol):
    name: str

    def capabilities(self) -> ProviderCapabilities: ...

    def complete(
        self,
        messages: list[ChatMessage],
        *,
        model: str,
        tools: list[ToolSpec] | None = None,
        response_format: ResponseFormat = "text",
        max_tokens: int | None = None,
        temperature: float = 0.2,
        trace_id: str,
    ) -> LLMResponse: ...


_RETRYABLE_HINTS = ("429", "rate", "timeout", "5", "unavailable")


def _is_retryable(err: Exception) -> bool:
    msg = str(err).lower()
    return any(h in msg for h in _RETRYABLE_HINTS)


class ProviderRouter:
    """Try providers in priority order; on retryable error advance to next.

    Never silently substitutes a stub response — raises ProviderUnavailable if all fail.
    """

    def __init__(self, providers: list[LLMProvider]) -> None:
        self._providers = providers

    def _available(self) -> list[LLMProvider]:
        ranked: list[tuple[int, int, LLMProvider]] = []
        for p in self._providers:
            cap = p.capabilities()
            if not cap.available:
                continue
            cost_rank = {"low": 0, "medium": 1, "high": 2}[cap.cost_tier]
            ranked.append((cap.priority_tier, cost_rank, p))
        ranked.sort(key=lambda t: (t[0], t[1]))
        return [p for _, _, p in ranked]

    def complete(
        self,
        messages: list[ChatMessage],
        *,
        model: str | None = None,
        tools: list[ToolSpec] | None = None,
        response_format: ResponseFormat = "text",
        max_tokens: int | None = None,
        temperature: float = 0.2,
        trace_id: str,
        fallback_models: list[str] | None = None,
    ) -> LLMResponse:
        providers = self._available()
        if not providers:
            raise ProviderUnavailable("no LLM providers configured/available")

        candidate_models: list[str | None] = [model] + list(fallback_models or [])
        last_err: Exception | None = None

        for provider in providers:
            cap = provider.capabilities()
            if tools and not cap.supports_tools:
                continue
            if response_format == "json" and not cap.supports_json_mode:
                continue
            for m in candidate_models:
                use_model = m or model or ""
                if not use_model:
                    continue
                try:
                    logger.info(
                        "llm.request provider=%s model=%s trace_id=%s",
                        provider.name,
                        use_model,
                        trace_id,
                    )
                    resp = provider.complete(
                        messages,
                        model=use_model,
                        tools=tools,
                        response_format=response_format,
                        max_tokens=max_tokens,
                        temperature=temperature,
                        trace_id=trace_id,
                    )
                    logger.info(
                        "llm.response provider=%s model=%s trace_id=%s finish=%s",
                        provider.name,
                        use_model,
                        trace_id,
                        resp.finish_reason,
                    )
                    return resp
                except ProviderError as e:
                    last_err = e
                    if not _is_retryable(e):
                        raise
                    logger.warning(
                        "llm.retryable_error provider=%s model=%s trace_id=%s err=%s",
                        provider.name,
                        use_model,
                        trace_id,
                        e,
                    )
                    continue
                except Exception as e:  # network etc.
                    last_err = e
                    if not _is_retryable(e):
                        raise
                    continue

        raise ProviderUnavailable(f"all providers exhausted (last_err={last_err})")
