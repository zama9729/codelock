"""In-memory temporary authorization. Invalidated when the process exits.

Expiry uses ``time.monotonic()`` so wall-clock changes cannot extend a session.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass
from enum import Enum

from codelock.constants import UNLOCK_DURATION_SECONDS, UNLOCK_DURATIONS
from codelock.exceptions import AuthorizationError


class UnlockDuration(str, Enum):
    ONCE = "once"
    MINUTES_5 = "5m"
    MINUTES_15 = "15m"
    MINUTES_30 = "30m"
    HOUR_1 = "1h"
    HOURS_4 = "4h"
    UNTIL_CLOSE = "until_close"
    MANUAL = "manual"

    @classmethod
    def parse(cls, value: str) -> UnlockDuration:
        text = str(value).strip().lower()
        aliases = {
            "unlock_once": "once",
            "5": "5m",
            "15": "15m",
            "60": "1h",
            "session": "until_close",
        }
        text = aliases.get(text, text)
        if text not in UNLOCK_DURATIONS:
            allowed = ", ".join(sorted(UNLOCK_DURATIONS))
            raise AuthorizationError(
                f"Unknown unlock duration. Allowed: {allowed}.",
            )
        return cls(text)


@dataclass
class UnlockSession:
    session_id: str
    project_id: str
    duration: UnlockDuration
    created_monotonic: float
    expires_monotonic: float | None
    remaining_uses: int | None
    scope: str = ""

    @property
    def kind(self) -> str:
        if self.duration is UnlockDuration.ONCE:
            return "unlock_once"
        if self.duration is UnlockDuration.UNTIL_CLOSE:
            return "until_close"
        if self.duration is UnlockDuration.MANUAL:
            return "manual"
        return "temporary_unlock"

    def as_dict(self) -> dict[str, object]:
        now = time.monotonic()
        remaining = None
        if self.expires_monotonic is not None:
            remaining = max(0.0, self.expires_monotonic - now)
        return {
            "session_id": self.session_id,
            "project_id": self.project_id,
            "scope": self.scope,
            "duration": self.duration.value,
            "kind": self.kind,
            "remaining_uses": self.remaining_uses,
            "remaining_seconds": remaining,
            "active": self.is_active(now),
        }

    def is_active(self, now: float | None = None) -> bool:
        clock = time.monotonic() if now is None else now
        if self.expires_monotonic is not None and clock >= self.expires_monotonic:
            return False
        if self.remaining_uses is not None and self.remaining_uses <= 0:
            return False
        return True


class SessionStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sessions: dict[str, UnlockSession] = {}

    def create(self, project_id: str, duration: UnlockDuration, scope: str = "") -> UnlockSession:
        now = time.monotonic()
        expires = None
        remaining_uses = None
        if duration is UnlockDuration.ONCE:
            remaining_uses = 1
        elif duration in {UnlockDuration.UNTIL_CLOSE, UnlockDuration.MANUAL}:
            expires = None
        else:
            expires = now + UNLOCK_DURATION_SECONDS[duration.value]
        session = UnlockSession(
            session_id=uuid.uuid4().hex,
            project_id=project_id,
            duration=duration,
            created_monotonic=now,
            expires_monotonic=expires,
            remaining_uses=remaining_uses,
            scope=scope,
        )
        with self._lock:
            self._sessions[_session_key(project_id, scope)] = session
        return session

    def get_active(self, project_id: str, scope: str = "") -> UnlockSession | None:
        key = _session_key(project_id, scope)
        with self._lock:
            session = self._sessions.get(key)
            if session is None:
                return None
            if not session.is_active():
                self._sessions.pop(key, None)
                return None
            return session

    def consume_if_once(self, project_id: str, scope: str = "") -> UnlockSession | None:
        """Return an active session, consuming a one-time grant."""
        key = _session_key(project_id, scope)
        with self._lock:
            session = self._sessions.get(key)
            if session is None or not session.is_active():
                self._sessions.pop(key, None)
                return None
            if session.remaining_uses is not None:
                session.remaining_uses -= 1
                if session.remaining_uses <= 0:
                    self._sessions.pop(key, None)
            return session

    def lock(self, project_id: str, scope: str | None = None) -> bool:
        with self._lock:
            if scope is None:
                prefix = f"{project_id}:"
                keys = [key for key in self._sessions if key == project_id or key.startswith(prefix)]
                changed = False
                for key in keys:
                    changed = self._sessions.pop(key, None) is not None or changed
                return changed
            return self._sessions.pop(_session_key(project_id, scope), None) is not None

    def active_scopes(self, project_id: str) -> set[str]:
        with self._lock:
            found: set[str] = set()
            prefix = f"{project_id}:"
            for key, session in list(self._sessions.items()):
                if key != project_id and not key.startswith(prefix):
                    continue
                if not session.is_active():
                    self._sessions.pop(key, None)
                    continue
                found.add(session.scope)
            return found

    def clear(self) -> None:
        with self._lock:
            self._sessions.clear()


def _session_key(project_id: str, scope: str = "") -> str:
    return f"{project_id}:{scope}"
