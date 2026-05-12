"""RedTeamScope: authorization gate for red-team-adjacent agent activity."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..errors import BlockedAction, ConfigError, ScopeDenied

logger = logging.getLogger(__name__)

# Always blocked, regardless of any scope authorization.
ALWAYS_BLOCKED_TTPS: frozenset[str] = frozenset(
    {
        "T1486",  # data encrypted for impact (ransomware)
        "T1485",  # data destruction
        "T1561",  # disk wipe
        "T1565",  # data manipulation
        "T1491",  # defacement
        "T1490",  # inhibit system recovery
    }
)


@dataclass(frozen=True)
class RedTeamScopeToken:
    engagement_id: str
    expires_at: datetime
    in_scope_keys: frozenset[str]
    allowed_ttps: frozenset[str]
    blocked_ttps: frozenset[str]


@dataclass
class RedTeamScope:
    engagement_id: str
    authorized_by: str
    signed_at: datetime
    expires_at: datetime
    in_scope: list[dict[str, str]] = field(default_factory=list)
    out_of_scope: list[str] = field(default_factory=list)
    allowed_ttps: list[str] = field(default_factory=list)
    blocked_ttps: list[str] = field(default_factory=list)
    rules_of_engagement: list[str] = field(default_factory=list)
    approval_gates: list[str] = field(default_factory=list)

    def issue_token(self, now: datetime | None = None) -> RedTeamScopeToken:
        now = now or datetime.now(UTC)
        if now > self.expires_at:
            raise ScopeDenied(f"scope expired at {self.expires_at.isoformat()}")
        in_scope_keys = frozenset(
            f"{item.get('asset_type','')}:{item.get('value','')}" for item in self.in_scope
        )
        return RedTeamScopeToken(
            engagement_id=self.engagement_id,
            expires_at=self.expires_at,
            in_scope_keys=in_scope_keys,
            allowed_ttps=frozenset(self.allowed_ttps),
            blocked_ttps=frozenset(self.blocked_ttps) | ALWAYS_BLOCKED_TTPS,
        )

    def check(
        self,
        *,
        target_keys: list[str],
        ttps: list[str],
        now: datetime | None = None,
    ) -> RedTeamScopeToken:
        """Validate a task against the scope. Raises ScopeDenied or BlockedAction."""
        now = now or datetime.now(UTC)
        if now > self.expires_at:
            raise ScopeDenied(f"scope expired at {self.expires_at.isoformat()}")

        token = self.issue_token(now=now)

        for ttp in ttps:
            if ttp in ALWAYS_BLOCKED_TTPS:
                raise BlockedAction(f"TTP {ttp} is always blocked (destructive/impact)")
            if ttp in token.blocked_ttps:
                raise BlockedAction(f"TTP {ttp} is blocked by scope")
            if token.allowed_ttps and ttp not in token.allowed_ttps:
                raise ScopeDenied(f"TTP {ttp} not in allowed_ttps; needs second-approval")

        for tk in target_keys:
            if tk not in token.in_scope_keys:
                raise ScopeDenied(f"target {tk} not in scope")

        return token


def load_scope_from_file(path: Path | str) -> RedTeamScope:
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"scope file not found: {p}")
    try:
        import yaml  # type: ignore
    except ImportError as e:
        raise ConfigError("PyYAML required to load scope file") from e
    data: dict[str, Any] = yaml.safe_load(p.read_text()) or {}
    return _scope_from_dict(data)


def _scope_from_dict(data: dict[str, Any]) -> RedTeamScope:
    required = ("engagement_id", "authorized_by", "signed_at", "expires_at")
    for k in required:
        if k not in data:
            raise ConfigError(f"scope missing required field: {k}")
    signed_at = _parse_dt(data["signed_at"])
    expires_at = _parse_dt(data["expires_at"])
    return RedTeamScope(
        engagement_id=str(data["engagement_id"]),
        authorized_by=str(data["authorized_by"]),
        signed_at=signed_at,
        expires_at=expires_at,
        in_scope=list(data.get("in_scope") or []),
        out_of_scope=list(data.get("out_of_scope") or []),
        allowed_ttps=list(data.get("allowed_ttps") or []),
        blocked_ttps=list(data.get("blocked_ttps") or []),
        rules_of_engagement=list(data.get("rules_of_engagement") or []),
        approval_gates=list(data.get("approval_gates") or []),
    )


def _parse_dt(v: Any) -> datetime:
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=UTC)
    return datetime.fromisoformat(str(v).replace("Z", "+00:00"))
