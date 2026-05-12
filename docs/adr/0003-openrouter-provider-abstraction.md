# ADR-0003: OpenRouter as primary LLM provider behind `ProviderRouter`

- **Status**: accepted
- **Date**: 2026-05-12
- **Deciders**: principal architect (security)

## Context

We need:

- Access to top-tier defensive-friendly models (Anthropic Claude, OpenAI, others) with one credential.
- A per-request capability check (tool-use, JSON-mode, context window) so calls don't fail silently on incompatible providers.
- Deterministic fallback behavior on rate-limit / 5xx — but **never** a silent "stub" answer that an analyst would mistake for a real model response.
- Compatibility with OpenClaw's optional model routing (when the orchestrator routes the LLM call itself).

## Decision

Adopt **OpenRouter** as the primary LLM endpoint. Wrap it (and any future provider) behind an `LLMProvider` protocol in `src/brown_agents/llm/provider.py`. A `ProviderRouter` ranks providers by `(priority_tier, cost_tier)`, filters by `capabilities()`, walks an ordered fallback chain of `(provider, model)` pairs, and **raises `ProviderUnavailable` on exhaustion** rather than returning a stub.

`OpenRouterProvider` (`src/brown_agents/llm/openrouter.py`) uses httpx (lazy-imported), supports tool-use and JSON-mode, sets `X-Trace-Id` for audit correlation, and accepts optional `HTTP-Referer` / `X-Title` for OpenRouter usage attribution.

A `OpenClawProvider` may be added later using the same protocol; the router will pick it transparently.

## Consequences

**Positive**
- One internal seam for every LLM call.
- Failure surface is explicit (`ProviderUnavailable`) — no silent degradation.
- Capability-driven routing prevents tool-use calls from landing on tool-incapable models.

**Negative**
- OpenRouter is a third-party dependency; outages or policy changes affect us. Mitigation: `ProviderRouter` makes adding another upstream cheap, and OpenClaw can also route models.
- We must keep `capabilities()` honest as upstream models evolve.

## Alternatives considered

- **Direct Anthropic / OpenAI SDKs**: rejected as primary — would require N integrations and N credentials.
- **LiteLLM**: viable; we may swap or compose later. OpenRouter currently meets the requirement with one key + simple HTTP.

## Safety / security impact

- Secrets (`OPENROUTER_API_KEY`) live in environment / secret manager. **They are never written to the repo, prompts, logs, or memory** — see `docs/user-guides/configuring-secrets.md`.
- All `complete()` calls emit `llm.request` / `llm.response` audit events with provider, model, finish reason, token usage, and a content hash where classification warrants — never raw content for `restricted` material.
- Provider clients must validate TLS and refuse plaintext HTTP (except `localhost` in dev).
