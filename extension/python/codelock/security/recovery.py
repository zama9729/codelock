"""Offline recovery key — never stores plaintext recovery material."""

from __future__ import annotations

import re
import secrets
import string
from pathlib import Path

from codelock.exceptions import AuthenticationError, SecretStoreError
from codelock.security.password import PasswordService
from codelock.storage.paths import AppPaths

_RECOVERY_FILE = "recovery.argon2"
_NORMALIZE = re.compile(r"[^A-Z0-9]")
_ALPHABET = string.ascii_uppercase + string.digits
# Exclude ambiguous characters for readability.
_SAFE = "".join(ch for ch in _ALPHABET if ch not in "0O1IL")


class RecoveryService:
    """Cryptographic recovery key — Argon2 hash only on disk."""

    def __init__(self, paths: AppPaths, passwords: PasswordService | None = None) -> None:
        self._paths = paths
        self._passwords = passwords or PasswordService()

    def recovery_path(self, project_id: str) -> Path:
        return self._paths.project_secrets_dir(project_id) / _RECOVERY_FILE

    def is_configured(self, project_id: str) -> bool:
        path = self.recovery_path(project_id)
        return path.is_file() and path.stat().st_size > 0

    @staticmethod
    def generate_key() -> str:
        """Generate a high-entropy recovery key (display format)."""
        raw = "".join(secrets.choice(_SAFE) for _ in range(16))
        return "-".join(raw[i : i + 4] for i in range(0, 16, 4))

    @staticmethod
    def normalize_key(value: str) -> str:
        return _NORMALIZE.sub("", str(value or "").upper())

    def setup(self, project_id: str, recovery_key: str) -> None:
        normalized = self.normalize_key(recovery_key)
        if len(normalized) < 16:
            raise SecretStoreError("Recovery key is too short.")
        encoded = self._passwords.hash_password(normalized)
        path = self.recovery_path(project_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(encoded + "\n", encoding="utf-8")

    def verify(self, project_id: str, recovery_key: str) -> bool:
        if not self.is_configured(project_id):
            raise AuthenticationError("No recovery key has been configured for this project.")
        normalized = self.normalize_key(recovery_key)
        try:
            stored = self.recovery_path(project_id).read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise SecretStoreError("Unable to read recovery data.", technical_detail=str(exc)) from exc
        return self._passwords.verify_password(normalized, stored)

    def clear(self, project_id: str) -> None:
        path = self.recovery_path(project_id)
        if path.exists():
            path.unlink()
