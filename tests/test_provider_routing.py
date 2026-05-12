from __future__ import annotations

import pytest

from brown_agents.errors import ProviderError, ProviderUnavailable
from brown_agents.llm.provider import (
    ChatMessage,
    LLMResponse,
    ProviderCapabilities,
    ProviderRouter,
)


class _FakeProvider:
    def __init__(self, name, *, avail=True, priority=10, raises=None, response_text="ok"):
        self.name = name
        self._avail = avail
        self._priority = priority
        self._raises = raises
        self._response_text = response_text
        self.calls = 0

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            available=self._avail,
            supports_tools=True,
            supports_json_mode=True,
            max_context_tokens=10000,
            cost_tier="medium",
            priority_tier=self._priority,
        )

    def complete(self, messages, *, model, tools=None, response_format="text",
                 max_tokens=None, temperature=0.2, trace_id):
        self.calls += 1
        if self._raises:
            raise self._raises
        return LLMResponse(
            text=self._response_text,
            model=model,
            provider=self.name,
            finish_reason="stop",
        )


def test_router_picks_highest_priority_available():
    a = _FakeProvider("a", priority=20)
    b = _FakeProvider("b", priority=5)
    router = ProviderRouter([a, b])
    r = router.complete([ChatMessage("user", "hi")], model="m", trace_id="t")
    assert r.provider == "b"
    assert b.calls == 1
    assert a.calls == 0


def test_router_skips_unavailable_provider():
    a = _FakeProvider("a", priority=5, avail=False)
    b = _FakeProvider("b", priority=10)
    router = ProviderRouter([a, b])
    r = router.complete([ChatMessage("user", "hi")], model="m", trace_id="t")
    assert r.provider == "b"


def test_router_retries_on_retryable_then_succeeds():
    a = _FakeProvider("a", priority=5, raises=ProviderError("429 rate limit"))
    b = _FakeProvider("b", priority=10)
    router = ProviderRouter([a, b])
    r = router.complete([ChatMessage("user", "hi")], model="m", trace_id="t")
    assert r.provider == "b"
    assert a.calls == 1


def test_router_raises_on_non_retryable():
    a = _FakeProvider("a", priority=5, raises=ProviderError("invalid auth"))
    b = _FakeProvider("b", priority=10)
    router = ProviderRouter([a, b])
    with pytest.raises(ProviderError):
        router.complete([ChatMessage("user", "hi")], model="m", trace_id="t")


def test_router_unavailable_when_none_configured():
    router = ProviderRouter([_FakeProvider("a", avail=False)])
    with pytest.raises(ProviderUnavailable):
        router.complete([ChatMessage("user", "hi")], model="m", trace_id="t")


def test_router_never_returns_stub():
    a = _FakeProvider("a", priority=5, raises=ProviderError("timeout"))
    b = _FakeProvider("b", priority=10, raises=ProviderError("500 unavailable"))
    router = ProviderRouter([a, b])
    with pytest.raises(ProviderUnavailable):
        router.complete([ChatMessage("user", "hi")], model="m", trace_id="t")
