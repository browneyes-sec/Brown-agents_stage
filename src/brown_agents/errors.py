"""Typed exceptions used across the framework."""
from __future__ import annotations


class BrownAgentsError(Exception):
    """Base for all framework errors."""


class ConfigError(BrownAgentsError):
    """Invalid or missing configuration."""


class ProviderUnavailable(BrownAgentsError):
    """All LLM providers exhausted or unreachable."""


class ProviderError(BrownAgentsError):
    """A specific provider returned an unrecoverable error."""


class ScopeDenied(BrownAgentsError):
    """RedTeamScope check failed for the requested task."""


class BlockedAction(BrownAgentsError):
    """The requested action is always blocked, regardless of scope."""


class MemoryWriteRejected(BrownAgentsError):
    """A memory write violated the metadata or classification rules."""


class ManifestError(BrownAgentsError):
    """Agent manifest is missing or invalid."""


class BudgetExceeded(BrownAgentsError):
    """Token, latency, or cost budget exceeded."""
