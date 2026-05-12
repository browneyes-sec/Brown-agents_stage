# LLM Providers — OpenClaw + OpenRouter abstraction

## Goals

- One internal interface (`LLMProvider`) for every concrete provider.
- Per-request routing by capability (long-context, JSON-mode, tool-use, cost-tier).
- Automatic fallback on provider error / rate limit.
- All providers ultimately reachable in one of two ways:
  - **OpenRouter** — primary, gives us access to multiple model vendors with one key.
  - **OpenClaw** — orchestrator-provided model access (when OpenClaw routes the LLM call itself).

## Interface

```python
class LLMProvider(Protocol):
    name: str

    def capabilities(self) -> ProviderCapabilities: ...

    def complete(
        self,
        messages: list[ChatMessage],
        *,
        model: str,
        tools: list[ToolSpec] | None = None,
        response_format: Literal["text", "json"] = "text",
        max_tokens: int | None = None,
        temperature: float = 0.2,
        trace_id: str,
    ) -> LLMResponse: ...
```

## Provider routing

`ProviderRouter` picks a provider per request:

1. Start with the agent's `model_preference` from its manifest.
2. Intersect with providers whose `capabilities()` satisfy the request (e.g. tool-use, JSON mode, context window).
3. Order by `(priority_tier, cost_tier)`.
4. Try in order; on retryable error (429, 5xx, timeout), advance to next provider.
5. If all exhausted, raise `ProviderUnavailable` — **never silently return a stubbed answer**.

## Environment configuration

```
OPENROUTER_API_KEY=...
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_DEFAULT_MODEL=anthropic/claude-opus-4
OPENROUTER_FALLBACK_MODELS=anthropic/claude-sonnet-4,openai/gpt-4o
OPENCLAW_ENDPOINT=https://openclaw.internal/api
OPENCLAW_API_KEY=...
OPENCLAW_DEFAULT_MODEL=claude-opus-4
LLM_REQUEST_TIMEOUT_S=60
LLM_MAX_RETRIES=2
```

## OpenRouter notes

- Use HTTP `Authorization: Bearer $OPENROUTER_API_KEY`.
- Model IDs follow `<vendor>/<model>` (e.g. `anthropic/claude-opus-4`).
- Set the `HTTP-Referer` and `X-Title` headers for OpenRouter usage attribution (configurable via env).

## OpenClaw notes

- OpenClaw can both **orchestrate** agents and **route LLM calls**. We use it for both when available.
- If OpenClaw is unreachable, `OpenClawProvider.capabilities()` returns `available=False` and `ProviderRouter` skips it.
- Authentication is via `OPENCLAW_API_KEY`. Endpoint via `OPENCLAW_ENDPOINT`.

## Observability

- Every `complete()` call emits `llm.request` and `llm.response` audit events with `trace_id`, provider, model, token usage, latency, and a content hash (never raw content) for restricted classifications.
- Token usage is aggregated per `case_id` and `agent` for budget enforcement.

## Security

- **Never** include real secrets in prompts. The orchestrator's packet builder is responsible for redaction.
- Provider clients must validate TLS, refuse plaintext HTTP (except `localhost` in dev), and clamp request timeouts.
