"""Append-only structured audit log. JSONL on disk."""
from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class AuditEvent:
    event: str
    trace_id: str
    agent: str | None = None
    case_id: str | None = None
    actor: str | None = None
    detail: dict[str, Any] = field(default_factory=dict)
    ts: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_json(self) -> str:
        payload = {
            "ts": self.ts.astimezone(UTC).isoformat(),
            "event": self.event,
            "trace_id": self.trace_id,
            "agent": self.agent,
            "case_id": self.case_id,
            "actor": self.actor,
            "detail": self.detail,
        }
        return json.dumps(payload, sort_keys=True, ensure_ascii=False)


class AuditLog:
    def __init__(self, path: Path | str) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def emit(self, event: AuditEvent) -> None:
        line = event.to_json()
        with self._lock, self._path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
        logger.debug("audit %s", line)

    def emit_simple(self, event: str, *, trace_id: str, **detail: Any) -> None:
        self.emit(AuditEvent(event=event, trace_id=trace_id, detail=detail))
