"""Append-only JSONL audit log in the per-user application data directory."""

from __future__ import annotations

import json
import threading
from pathlib import Path

from codelock.audit.models import AuditEvent
from codelock.constants import DEFAULT_AUDIT_LIMIT, MAX_AUDIT_LIMIT
from codelock.storage.paths import AppPaths


class AuditLogger:
    def __init__(self, paths: AppPaths) -> None:
        self._paths = paths
        self._lock = threading.Lock()

    def log_path(self, project_id: str) -> Path:
        directory = self._paths.project_audit_dir(project_id)
        directory.mkdir(parents=True, exist_ok=True)
        return directory / "events.jsonl"

    def record(self, event: AuditEvent) -> AuditEvent:
        path = self.log_path(event.project_id)
        line = json.dumps(event.as_dict(), ensure_ascii=False) + "\n"
        with self._lock:
            with path.open("a", encoding="utf-8") as handle:
                handle.write(line)
        return event

    def query(self, project_id: str, *, limit: int = DEFAULT_AUDIT_LIMIT) -> list[AuditEvent]:
        cap = min(max(1, limit), MAX_AUDIT_LIMIT)
        path = self.log_path(project_id)
        if not path.exists():
            return []
        with self._lock:
            lines = path.read_text(encoding="utf-8").splitlines()
        events: list[AuditEvent] = []
        for line in lines[-cap:]:
            if not line.strip():
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            events.append(_event_from_dict(data))
        return list(reversed(events))


def _event_from_dict(data: dict[str, object]) -> AuditEvent:
    extra = data.get("extra")
    return AuditEvent(
        timestamp=str(data.get("timestamp", "")),
        project_id=str(data.get("project_id", "")),
        path=str(data.get("path", "")),
        operation=str(data.get("operation", "")),
        result=str(data.get("result", "")),
        mode=str(data["mode"]) if data.get("mode") else None,
        authorization=str(data["authorization"]) if data.get("authorization") else None,
        source=str(data.get("source") or "unknown"),
        reason=str(data["reason"]) if data.get("reason") else None,
        extra=extra if isinstance(extra, dict) else {},
    )
