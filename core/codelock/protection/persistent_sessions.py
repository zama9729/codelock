"""Persistent authorization sessions — opaque tokens, never passwords."""

from __future__ import annotations

import base64
import json
import secrets
import threading
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from codelock.protection.sessions import SessionStore, UnlockDuration, UnlockSession
from codelock.storage.paths import AppPaths

_MACHINE_KEY = "machine.key"
_PERSISTED = "sessions.enc"


@dataclass
class PersistedSession:
    session_id: str
    project_id: str
    scope: str
    duration: str
    expires_at: str | None
    remaining_uses: int | None

    def to_unlock_session(self) -> UnlockSession:
        duration = UnlockDuration.parse(self.duration)
        expires_mono = None
        if self.expires_at:
            try:
                expires_dt = datetime.fromisoformat(self.expires_at)
                remaining = (expires_dt - datetime.now(timezone.utc)).total_seconds()
                expires_mono = time.monotonic() + max(0.0, remaining)
            except ValueError:
                expires_mono = None
        return UnlockSession(
            session_id=self.session_id,
            project_id=self.project_id,
            duration=duration,
            created_monotonic=time.monotonic(),
            expires_monotonic=expires_mono,
            remaining_uses=self.remaining_uses,
            scope=self.scope,
        )


class PersistentSessionStore:
    """Wraps SessionStore with encrypted disk persistence for timed sessions."""

    PERSISTABLE = frozenset({"5m", "15m", "30m", "1h", "4h", "manual"})

    def __init__(self, paths: AppPaths, inner: SessionStore | None = None) -> None:
        self._paths = paths
        self._inner = inner or SessionStore()
        self._lock = threading.Lock()
        self._fernet = Fernet(self._machine_fernet_key())
        self._load_all()

    @property
    def inner(self) -> SessionStore:
        return self._inner

    def create(self, project_id: str, duration: UnlockDuration, scope: str = "") -> UnlockSession:
        session = self._inner.create(project_id, duration, scope=scope)
        if duration.value in self.PERSISTABLE:
            self._persist_project(project_id)
        return session

    def get_active(self, project_id: str, scope: str = "") -> UnlockSession | None:
        return self._inner.get_active(project_id, scope)

    def consume_if_once(self, project_id: str, scope: str = "") -> UnlockSession | None:
        session = self._inner.consume_if_once(project_id, scope)
        if session is None:
            self._persist_project(project_id)
        return session

    def lock(self, project_id: str, scope: str | None = None) -> bool:
        changed = self._inner.lock(project_id, scope)
        if changed:
            self._persist_project(project_id)
        return changed

    def active_scopes(self, project_id: str) -> set[str]:
        return self._inner.active_scopes(project_id)

    def clear(self) -> None:
        self._inner.clear()
        for path in (self._paths.root / "sessions").glob("*.enc"):
            try:
                path.unlink()
            except OSError:
                continue

    def _machine_fernet_key(self) -> bytes:
        path = self._paths.root / _MACHINE_KEY
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_file():
            raw = path.read_bytes()
        else:
            raw = secrets.token_bytes(32)
            path.write_bytes(raw)
        return base64.urlsafe_b64encode(raw)

    def _session_file(self, project_id: str) -> Path:
        folder = self._paths.root / "sessions"
        folder.mkdir(parents=True, exist_ok=True)
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in project_id)
        return folder / f"{safe}.enc"

    def _load_all(self) -> None:
        folder = self._paths.root / "sessions"
        if not folder.is_dir():
            return
        for path in folder.glob("*.enc"):
            try:
                payload = json.loads(self._fernet.decrypt(path.read_bytes()).decode("utf-8"))
            except (OSError, InvalidToken, json.JSONDecodeError, UnicodeDecodeError):
                continue
            for item in payload.get("sessions", []):
                try:
                    persisted = PersistedSession(**item)
                except TypeError:
                    continue
                if persisted.expires_at:
                    try:
                        expires = datetime.fromisoformat(persisted.expires_at)
                        if expires <= datetime.now(timezone.utc):
                            continue
                    except ValueError:
                        continue
                session = persisted.to_unlock_session()
                if session.is_active():
                    key = f"{session.project_id}:{session.scope}"
                    self._inner._sessions[key] = session  # noqa: SLF001

    def _persist_project(self, project_id: str) -> None:
        with self._lock:
            prefix = f"{project_id}:"
            sessions: list[dict[str, object]] = []
            for key, session in list(self._inner._sessions.items()):  # noqa: SLF001
                if key != project_id and not key.startswith(prefix):
                    continue
                if session.duration.value not in self.PERSISTABLE:
                    continue
                if not session.is_active():
                    continue
                expires_at = None
                if session.expires_monotonic is not None:
                    remaining = max(0.0, session.expires_monotonic - time.monotonic())
                    expires_at = (datetime.now(timezone.utc) + timedelta(seconds=remaining)).isoformat()
                sessions.append(
                    asdict(
                        PersistedSession(
                            session_id=session.session_id,
                            project_id=session.project_id,
                            scope=session.scope,
                            duration=session.duration.value,
                            expires_at=expires_at,
                            remaining_uses=session.remaining_uses,
                        )
                    )
                )
            path = self._session_file(project_id)
            if not sessions:
                if path.exists():
                    path.unlink()
                return
            blob = json.dumps({"sessions": sessions}).encode("utf-8")
            path.write_bytes(self._fernet.encrypt(blob))
