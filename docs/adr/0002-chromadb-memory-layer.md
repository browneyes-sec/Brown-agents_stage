# ADR-0002: ChromaDB for persistent vector memory

- **Status**: accepted
- **Date**: 2026-05-12
- **Deciders**: principal architect (security), data

## Context

Agents need durable, retrievable context across runs (prior hunts, threat intel, detection library, case timelines). Requirements:

- Pure-Python, license-clean, dev-friendly.
- Per-collection metadata filtering, so we can enforce **classification / TLP** at the wrapper layer rather than relying on every agent to do it correctly.
- Local persistence for dev/air-gapped, with a clean path to a hosted deployment.

## Decision

Use **ChromaDB** as the only persistent vector store. All access goes through `ChromaMemoryClient` in `src/brown_agents/memory/chroma_client.py`, which:

- Enforces the namespace `<env>__<tenant>__<purpose>` (validated by regex).
- Validates every write against `MemoryMetadata` (source, classification, TLP, retention, schema_version, ...).
- Rejects writes whose text matches credential / private-key patterns.
- Filters reads by the caller's declared `max_classification` and `max_tlp`.
- Runs a periodic `sweep()` to delete records past their retention.

If `chromadb` is not installed, a built-in in-memory backend (`_InMemoryCollection`) satisfies the same `_CollectionBackend` protocol so tests and dev loops run offline.

## Consequences

**Positive**
- Single audited entry point to memory; classification/TLP cannot be bypassed by a buggy caller.
- Trivial local dev with `PersistentClient(path=...)`; production switches via `CHROMA_HOST/PORT`.
- Optional dependency — core import surface stays small.

**Negative**
- We rely on Chroma's filter semantics for `where` queries; the in-memory stub re-implements a minimal subset (`$in`, `$ne`, `$lt`).
- Cross-collection joins are application-level.

## Alternatives considered

- **Postgres + pgvector**: more ops-heavy for dev; better long-term for hosted scale. We may add it as an additional backend behind the same wrapper.
- **FAISS / in-memory only**: no metadata, no per-record retention — fails the classification requirement.

## Safety / security impact

Positive. Classification/TLP enforcement is centralized in the wrapper, including a credential-pattern scan on writes (AWS, GCP, Slack, generic `sk-…`, PEM private-key blocks). `tlp:red` writes are logged with a structured warning. Retention is enforced in code via `sweep()`.
