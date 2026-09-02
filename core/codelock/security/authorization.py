"""Password verification with monotonic backoff. Never logs the password."""

from __future__ import annotations

import threading
import time

from codelock.constants import AUTH_FAILURE_DELAYS, AUTH_FAILURE_MAX_DELAY
from codelock.exceptions import AuthenticationError, SecretStoreError
from codelock.security.password import PasswordService
from codelock.security.secrets import SecretStore


class AuthorizationService:
    def __init__(self, secrets: SecretStore, passwords: PasswordService | None = None) -> None:
        self._secrets = secrets
        self._passwords = passwords or PasswordService()
        self._lock = threading.Lock()
        self._failures: dict[str, int] = {}

    def has_password(self, project_id: str, lock_id: str = "") -> bool:
        if lock_id:
            return self._secrets.has_lock(project_id, lock_id)
        return self._secrets.has_password(project_id)

    def set_password(self, project_id: str, password: str, lock_id: str = "") -> None:
        encoded = self._passwords.hash_password(password)
        self._secrets.save_password_hash(project_id, encoded, lock_id=lock_id)
        with self._lock:
            self._failures.pop(_fail_key(project_id, lock_id), None)

    def verify_password(self, project_id: str, password: str, lock_id: str = "") -> bool:
        key = _fail_key(project_id, lock_id)
        self._apply_backoff(key)
        try:
            encoded = self._secrets.load_password_hash(project_id, lock_id=lock_id)
        except SecretStoreError:
            raise
        try:
            ok = self._passwords.verify_password(password, encoded)
        except AuthenticationError:
            self._record_failure(key)
            raise
        if ok:
            with self._lock:
                self._failures.pop(key, None)
            return True
        self._record_failure(key)
        return False

    def delete_password(self, project_id: str, lock_id: str = "") -> None:
        self._secrets.delete_password_hash(project_id, lock_id=lock_id)
        with self._lock:
            self._failures.pop(_fail_key(project_id, lock_id), None)

    def delete_all(self, project_id: str) -> None:
        self._secrets.delete_all_locks(project_id)
        with self._lock:
            drop = [key for key in self._failures if key == project_id or key.startswith(f"{project_id}:")]
            for key in drop:
                self._failures.pop(key, None)

    def _record_failure(self, key: str) -> None:
        with self._lock:
            self._failures[key] = self._failures.get(key, 0) + 1

    def _apply_backoff(self, key: str) -> None:
        with self._lock:
            count = self._failures.get(key, 0)
        if count <= 0:
            return
        if count < len(AUTH_FAILURE_DELAYS):
            delay = AUTH_FAILURE_DELAYS[count]
        else:
            delay = AUTH_FAILURE_MAX_DELAY
        if delay > 0:
            time.sleep(delay)


def _fail_key(project_id: str, lock_id: str) -> str:
    return f"{project_id}:{lock_id}" if lock_id else project_id
