"""OpenRouter provider. HTTP client is built lazily so the module imports without httpx."""
from __future__ import annotations

import json
import logging
from typing import Any

from ..errors import ProviderError
from .provider import (
    ChatMessage,
    LLMResponse,
    ProviderCapabilities,
    ResponseFormat,
    ToolSpec,
)

logger = logging.getLogger(__name__)


class OpenRouterProvider:
    name = "openrouter"

    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str,
        default_model: str,
        http_referer: str | None = None,
        x_title: str | None = None,
        timeout_s: int = 60,
        max_retries: int = 2,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._default_model = default_model
        self._http_referer = http_referer
        self._x_title = x_title
        self._timeout_s = timeout_s
        self._max_retries = max_retries

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            available=bool(self._api_key),
            supports_tools=True,
            supports_json_mode=True,
            max_context_tokens=200_000,
            cost_tier="medium",
            priority_tier=10,
        )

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
    ) -> LLMResponse:
        try:
            import httpx  # type: ignore
        except ImportError as e:
            raise ProviderError("httpx not installed; cannot reach OpenRouter") from e

        if not self._api_key:
            raise ProviderError("OPENROUTER_API_KEY not set")

        body: dict[str, Any] = {
            "model": model or self._default_model,
            "messages": [_msg_to_dict(m) for m in messages],
            "temperature": temperature,
        }
        if max_tokens is not None:
            body["max_tokens"] = max_tokens
        if response_format == "json":
            body["response_format"] = {"type": "json_object"}
        if tools:
            body["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.parameters,
                    },
                }
                for t in tools
            ]

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "X-Trace-Id": trace_id,
        }
        if self._http_referer:
            headers["HTTP-Referer"] = self._http_referer
        if self._x_title:
            headers["X-Title"] = self._x_title

        url = f"{self._base_url}/chat/completions"
        try:
            with httpx.Client(timeout=self._timeout_s) as client:
                resp = client.post(url, headers=headers, content=json.dumps(body))
        except httpx.HTTPError as e:
            raise ProviderError(f"openrouter http error: {e}") from e

        if resp.status_code >= 400:
            raise ProviderError(f"openrouter {resp.status_code}: {resp.text[:500]}")

        data = resp.json()
        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        return LLMResponse(
            text=msg.get("content") or "",
            model=data.get("model", model),
            provider=self.name,
            finish_reason=choice.get("finish_reason", "stop"),
            usage=data.get("usage", {}) or {},
            tool_calls=msg.get("tool_calls", []) or [],
        )


def _msg_to_dict(m: ChatMessage) -> dict[str, Any]:
    d: dict[str, Any] = {"role": m.role, "content": m.content}
    if m.name:
        d["name"] = m.name
    if m.tool_call_id:
        d["tool_call_id"] = m.tool_call_id
    return d
