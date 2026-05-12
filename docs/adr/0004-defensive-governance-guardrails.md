# ADR-0004: Defensive-only posture with `RedTeamScope` authorization gate

- **Status**: accepted
- **Date**: 2026-05-12
- **Deciders**: principal architect (security), governance / legal liaison

## Context

This project is a cybersecurity Multi-Agent Framework. It is at risk of being repurposed (intentionally or accidentally) for offensive automation. We need guardrails that are **codified**, not just documented, and that survive a careless or adversarial caller.

## Decision

We adopt a **defensive-first** posture, implemented in three layers:

1. **Documentation**: `CLAUDE.md` §2 and `docs/context-engineering/06-red-team-governance.md` list always-blocked actions, allowed defensive actions, and the authorization model.
2. **Code guardrails**:
   - `ALWAYS_BLOCKED_TTPS` in `src/brown_agents/governance/scope.py` blocks destructive techniques (T1486, T1485, T1561, T1565, T1491, T1490) **regardless of any scope file** — even if a misconfigured scope mistakenly lists them as allowed.
   - `RedTeamScope.check()` validates every red-team-adjacent task against engagement scope, allowed TTPs, blocked TTPs, expiry, and target-in-scope predicates. Failure raises `ScopeDenied` or `BlockedAction`.
   - The `ChromaMemoryClient.write()` rejects content matching credential / private-key patterns.
3. **Audit**: every agent run emits structured events (`packet.built`, `agent.ok`, `agent.refused`, `scope.denied`, `blocked_action`) via the append-only `AuditLog` (JSONL). See `docs/audits/audit-log-format.md`.

Agents declare `safety_profile` in their manifest. `redteam-scoped` agents MUST call `RedTeamScope.check` before any tool or LLM call. The default `defensive` profile is for analyst-assistive agents that never need scope.

## Consequences

**Positive**
- Guardrails are tested (`tests/test_governance_scope.py`) and cannot be silently disabled.
- Always-blocked TTPs are a hard floor — invariant under misconfiguration.
- Audit trail is structured and machine-readable.

**Negative**
- Some legitimate purple-team workflows require an explicit `RedTeamScope` document, which is process overhead. We consider this acceptable.

## Alternatives considered

- **Policy-as-prompt only**: rejected. Prompt-only guardrails can be social-engineered or drift across model versions.
- **External policy engine (OPA/Rego)**: viable for future enterprise deployment; out of scope for the initial scaffolding.

## Safety / security impact

This ADR **defines** the safety posture. Any future ADR that proposes relaxing it must be accepted with a second-reviewer note in the PR body (see `CLAUDE.md` §10). Future ADRs MUST cross-reference this one.
