"""Local secret storage. Hashes only — never plaintext.

Stored under the per-user application data directory, isolated by OS account.
Optional OS keyring integration is attempted; file storage is the baseline
so the product works fully offline without extra services.
"""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path

from codelock.exceptions import SecretStoreError
from codelock.storage.paths import AppPaths


PASSWORD_FILENAME = "password.argon2"
_LOCK_ID = re.compile(r"^[a-fA-F0-9]{8,32}$")


class SecretStore:
    def __init__(self, paths: AppPaths) -> None:
        self._paths = paths

    def password_hash_path(self, project_id: str) -> Path:
        return self._paths.project_secrets_dir(project_id) / PASSWORD_FILENAME

    def lock_hash_path(self, project_id: str, lock_id: str) -> Path:
        return self._paths.project_secrets_dir(project_id) / "locks" / f"{_safe_lock_id(lock_id)}.argon2"

    def has_password(self, project_id: str) -> bool:
        path = self.password_hash_path(project_id)
        return path.is_file() and path.stat().st_size > 0

    def has_lock(self, project_id: str, lock_id: str) -> bool:
        path = self.lock_hash_path(project_id, lock_id)
        return path.is_file() and path.stat().st_size > 0

    def load_password_hash(self, project_id: str, lock_id: str = "") -> str:
        path = self.lock_hash_path(project_id, lock_id) if lock_id else self.password_hash_path(project_id)
        if not path.is_file():
            raise SecretStoreError(
                "No password has been set for this lock." if lock_id else "No password has been set for this project."
            )
        try:
            data = path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise SecretStoreError(
                "Unable to read stored password data.",
                technical_detail=str(exc),
            ) from exc
        if not data.startswith("$argon2"):
            raise SecretStoreError(
                "Stored password data is corrupted.",
                technical_detail="Hash prefix is not Argon2.",
            )
        return data

    def save_password_hash(self, project_id: str, encoded_hash: str, lock_id: str = "") -> None:
        if not encoded_hash.startswith("$argon2"):
            raise SecretStoreError(
                "Refusing to store a value that is not an Argon2 hash.",
            )
        path = self.lock_hash_path(project_id, lock_id) if lock_id else self.password_hash_path(project_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        try:
            tmp.write_text(encoded_hash + "\n", encoding="utf-8")
            _restrict_permissions(tmp)
            tmp.replace(path)
            _restrict_permissions(path)
        except OSError as ext:
            raise SecretStoreError(
                "Unable to store password data.",
                technical_detail=str(ext),
            ) from ext

    def delete_password_hash(self, project_id: str, lock_id: str = "") -> None:
        path = self.lock_hash_path(project_id, lock_id) if lock_id else self.password_hash_path(project_id)
        if path.exists():
            try:
                path.unlink()
            except OSError as exc:
                raise SecretStoreError(
                    "Unable to remove stored password data.",
                    technical_detail=str(exc),
                ) from exc

    def delete_all_locks(self, project_id: str) -> None:
        folder = self._paths.project_secrets_dir(project_id) / "locks"
        if not folder.is_dir():
            self.delete_password_hash(project_id)
            return
        for item in folder.glob("*.argon2"):
            try:
                item.unlink()
            except OSError:
                continue
        self.delete_password_hash(project_id)


def _safe_lock_id(lock_id: str) -> str:
    value = str(lock_id or "").strip()
    if not _LOCK_ID.fullmatch(value):
        raise SecretStoreError("Invalid lock identifier.")
    return value.lower()


def _restrict_permissions(path: Path) -> None:
    """Best-effort owner-only permissions. Windows ACLs are left to the OS profile."""
    if os.name == "nt":
        return
    try:
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        return
