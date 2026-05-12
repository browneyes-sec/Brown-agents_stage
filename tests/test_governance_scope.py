from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from brown_agents.errors import BlockedAction, ScopeDenied
from brown_agents.governance.scope import ALWAYS_BLOCKED_TTPS, RedTeamScope


def _scope(**kw) -> RedTeamScope:
    now = datetime.now(UTC)
    base = dict(
        engagement_id="ENG-1",
        authorized_by="ciso@example",
        signed_at=now - timedelta(days=1),
        expires_at=now + timedelta(days=30),
        in_scope=[{"asset_type": "cidr", "value": "10.0.0.0/8"}],
        allowed_ttps=["T1059.001"],
        blocked_ttps=["T1110.001"],
    )
    base.update(kw)
    return RedTeamScope(**base)  # type: ignore[arg-type]


def test_in_scope_allowed_ttp_ok():
    s = _scope()
    token = s.check(target_keys=["cidr:10.0.0.0/8"], ttps=["T1059.001"])
    assert token.engagement_id == "ENG-1"


def test_out_of_scope_target_denied():
    s = _scope()
    with pytest.raises(ScopeDenied):
        s.check(target_keys=["cidr:192.168.0.0/16"], ttps=["T1059.001"])


def test_blocked_ttp_blocked():
    s = _scope()
    with pytest.raises(BlockedAction):
        s.check(target_keys=["cidr:10.0.0.0/8"], ttps=["T1110.001"])


def test_always_blocked_ttp_always_blocked_even_if_listed():
    s = _scope(allowed_ttps=["T1486"])  # destructive — must still be blocked
    with pytest.raises(BlockedAction):
        s.check(target_keys=["cidr:10.0.0.0/8"], ttps=["T1486"])


def test_ttp_not_in_allowed_list_requires_approval():
    s = _scope()
    with pytest.raises(ScopeDenied):
        s.check(target_keys=["cidr:10.0.0.0/8"], ttps=["T1003"])


def test_expired_scope_denied():
    now = datetime.now(UTC)
    s = _scope(signed_at=now - timedelta(days=10), expires_at=now - timedelta(days=1))
    with pytest.raises(ScopeDenied):
        s.check(target_keys=["cidr:10.0.0.0/8"], ttps=["T1059.001"])


def test_always_blocked_set_nonempty():
    assert "T1486" in ALWAYS_BLOCKED_TTPS
    assert "T1485" in ALWAYS_BLOCKED_TTPS
