"""Structured logging. User messages stay separate from diagnostics.

Never log passwords, hashes, tokens, or secret material.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

_SENSITIVE_KEYS = frozenset(
    {
        "password",
        "passwd",
        "secret",
        "hash",
        "token",
        "api_key",
        "apikey",
        "authorization_header",
        "bearer",
        "credential",
        "private_key",
    }
)


class _RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra = getattr(record, "data", None)
        if isinstance(extra, dict):
            payload["data"] = _redact(extra)
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        redacted = {}
        for key, item in value.items():
            if str(key).lower() in _SENSITIVE_KEYS:
                redacted[key] = "[redacted]"
            else:
                redacted[key] = _redact(item)
        return redacted
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def configure_logging(*, diagnostic: bool = False, stream: Any | None = None) -> logging.Logger:
    logger = logging.getLogger("codelock")
    logger.handlers.clear()
    logger.setLevel(logging.DEBUG if diagnostic else logging.INFO)
    handler = logging.StreamHandler(stream or sys.stderr)
    handler.setFormatter(_RedactingFormatter())
    logger.addHandler(handler)
    logger.propagate = False
    return logger


def get_logger() -> logging.Logger:
    logger = logging.getLogger("codelock")
    if not logger.handlers:
        configure_logging()
    return logger
