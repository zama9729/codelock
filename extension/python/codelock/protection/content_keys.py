"""In-memory content decryption keys for active unlock sessions.

Derived keys are cached only while a session is active. Plaintext passwords
are never stored.
"""

from __future__ import annotations

import threading

from codelock.storage.content_vault import ContentVault, derive_content_key


class ContentKeyCache:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._keys: dict[str, bytes] = {}

    def cache_unlock(self, project_id: str, lock_id: str, password: str, vault: ContentVault) -> None:
        with self._lock:
            for record in vault.list_encrypted():
                if record.lock_id != lock_id:
                    continue
                rel = record.relative_path.replace("\\", "/")
                self._keys[_key(project_id, rel)] = derive_content_key(password, lock_id, rel)

    def get(self, project_id: str, relative_path: str) -> bytes | None:
        rel = relative_path.replace("\\", "/").lstrip("/")
        with self._lock:
            return self._keys.get(_key(project_id, rel))

    def clear_project(self, project_id: str) -> None:
        prefix = f"{project_id}:"
        with self._lock:
            for key in list(self._keys):
                if key.startswith(prefix):
                    self._keys.pop(key, None)

    def clear_lock(self, project_id: str, lock_id: str, vault: ContentVault) -> None:
        with self._lock:
            for record in vault.list_encrypted():
                if record.lock_id != lock_id:
                    continue
                rel = record.relative_path.replace("\\", "/")
                self._keys.pop(_key(project_id, rel), None)

    def clear_all(self) -> None:
        with self._lock:
            self._keys.clear()


def _key(project_id: str, relative_path: str) -> str:
    return f"{project_id}:{relative_path.replace(chr(92), '/').lstrip('/')}"
