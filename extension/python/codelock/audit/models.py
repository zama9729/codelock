"""Audit event model. Never stores passwords, hashes, or secrets."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

_FORBIDDEN_KEYS = frozenset(
    {
        "password",
        "passwd",
        "secret",
        "hash",
        "token",
        "api_key",
        "apikey",
    }
)


@dataclass
class AuditEvent:
    timestamp: str
    project_id: str
    path: str
    operation: str
    result: str
    mode: str | None = None
    authorization: str | None = None
    source: str | None = "unknown"
    reason: str | None = None
    provenance_source: str | None = None
    provenance_confidence: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        *,
        project_id: str,
        path: str,
        operation: str,
        result: str,
        mode: str | None = None,
        authorization: str | None = None,
        source: str | None = "unknown",
        reason: str | None = None,
        provenance_source: str | None = None,
        provenance_confidence: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> AuditEvent:
        return cls(
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            project_id=project_id,
            path=path,
            operation=operation,
            result=result,
            mode=mode,
            authorization=authorization,
            source=source or "unknown",
            reason=reason,
            provenance_source=provenance_source,
            provenance_confidence=provenance_confidence,
            extra=_sanitize(extra or {}),
        )

    def as_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        if not payload["extra"]:
            payload.pop("extra")
        return payload

    def format_human(self) -> str:
        lines = [
            self.timestamp,
            "",
            f"Operation:\n{self.operation}",
            "",
            f"File:\n{self.path}",
        ]
        if self.mode:
            lines.extend(["", f"Protection:\n{self.mode.upper()}"])
        lines.extend(["", f"Result:\n{self.result}"])
        if self.authorization:
            lines.extend(["", f"Authorization:\n{self.authorization}"])
        if self.source and self.source != "unknown":
            lines.extend(["", f"Source:\n{self.source}"])
        if self.provenance_source:
            lines.extend(["", f"Provenance:\n{self.provenance_source.upper()}"])
        if self.provenance_confidence:
            lines.extend(["", f"Confidence:\n{self.provenance_confidence.upper()}"])
        if self.reason:
            lines.extend(["", f"Reason:\n{self.reason}"])
        return "\n".join(lines) + "\n"


def _sanitize(extra: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for key, value in extra.items():
        if str(key).lower() in _FORBIDDEN_KEYS:
            continue
        if isinstance(value, str) and str(key).lower() in _FORBIDDEN_KEYS:
            continue
        cleaned[key] = value
    return cleaned
