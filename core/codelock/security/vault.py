"""Encrypted local password backup vault.

Passwords are never stored in plaintext on disk. The vault file is AES-encrypted
with a key derived from the user's backup password (PBKDF2 + Fernet).
"""

from __future__ import annotations

import base64
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from codelock.exceptions import AuthenticationError, SecretStoreError
from codelock.security.password import PasswordService
from codelock.storage.paths import AppPaths

_VAULT_FILE = "vault.enc"
_META_FILE = "vault.meta.json"
_SESSION_TTL = 30 * 60


@dataclass
class VaultEntry:
    path: str
    lock_id: str
    password: str

    def as_dict(self) -> dict[str, str]:
        return {"path": self.path, "lock_id": self.lock_id, "password": self.password}


class PasswordVault:
    def __init__(self, paths: AppPaths, passwords: PasswordService) -> None:
        self._paths = paths
        self._passwords = passwords
        self._sessions: dict[str, tuple[Fernet, float]] = {}

    def has_backup(self, project_id: str) -> bool:
        return self._meta_path(project_id).is_file()

    def set_backup_password(self, project_id: str, backup_password: str) -> None:
        if not backup_password:
            raise AuthenticationError("Backup password is required.")
        salt = os.urandom(16)
        meta = {
            "salt": base64.b64encode(salt).decode("ascii"),
            "verifier": self._passwords.hash_password(backup_password),
        }
        self._write_meta(project_id, meta)
        fernet = self._derive_fernet(backup_password, salt)
        self._write_entries(project_id, fernet, [])
        self._open_session(project_id, fernet)

    def unlock(self, project_id: str, backup_password: str) -> None:
        fernet = self._fernet_for_password(project_id, backup_password)
        self._open_session(project_id, fernet)

    def session_active(self, project_id: str) -> bool:
        session = self._sessions.get(project_id)
        if not session:
            return False
        if time.monotonic() > session[1]:
            self._sessions.pop(project_id, None)
            return False
        return True

    def record(self, project_id: str, path: str, lock_id: str, password: str) -> None:
        if not password or not self.has_backup(project_id):
            return
        fernet = self._active_fernet(project_id)
        if fernet is None:
            return
        entries = self._load_entries(project_id, fernet)
        entries = [item for item in entries if item.path != path]
        entries.append(VaultEntry(path=path, lock_id=lock_id or "", password=password))
        self._write_entries(project_id, fernet, entries)

    def remove_path(self, project_id: str, path: str) -> None:
        if not self.has_backup(project_id):
            return
        fernet = self._active_fernet(project_id)
        if fernet is None:
            return
        entries = [item for item in self._load_entries(project_id, fernet) if item.path != path]
        self._write_entries(project_id, fernet, entries)

    def export_blob(self, project_id: str, backup_password: str) -> dict[str, str]:
        if not self.has_backup(project_id):
            raise SecretStoreError("No password backup has been set up for this project.")
        self._fernet_for_password(project_id, backup_password)
        meta = self._read_meta(project_id)
        payload = self._vault_path(project_id).read_bytes()
        return {
            "filename": "codelock-password-backup.clvault",
            "meta": json.dumps(meta),
            "payload_base64": base64.b64encode(payload).decode("ascii"),
        }

    def view_entries(self, project_id: str, backup_password: str) -> list[dict[str, str]]:
        fernet = self._fernet_for_password(project_id, backup_password)
        self._open_session(project_id, fernet)
        return [item.as_dict() for item in self._load_entries(project_id, fernet)]

    def _active_fernet(self, project_id: str) -> Fernet | None:
        session = self._sessions.get(project_id)
        if not session:
            return None
        if time.monotonic() > session[1]:
            self._sessions.pop(project_id, None)
            return None
        return session[0]

    def _open_session(self, project_id: str, fernet: Fernet) -> None:
        self._sessions[project_id] = (fernet, time.monotonic() + _SESSION_TTL)

    def _fernet_for_password(self, project_id: str, backup_password: str) -> Fernet:
        if not self.has_backup(project_id):
            raise SecretStoreError("Set a backup password first.")
        meta = self._read_meta(project_id)
        salt = base64.b64decode(meta["salt"])
        if not self._passwords.verify_password(backup_password, meta["verifier"]):
            raise AuthenticationError("Incorrect backup password.")
        fernet = self._derive_fernet(backup_password, salt)
        try:
            self._load_entries(project_id, fernet)
        except InvalidToken as exc:
            raise SecretStoreError("Password backup data is corrupted.") from exc
        return fernet

    def _derive_fernet(self, password: str, salt: bytes) -> Fernet:
        key = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=600_000,
        ).derive(password.encode("utf-8"))
        return Fernet(base64.urlsafe_b64encode(key))

    def _load_entries(self, project_id: str, fernet: Fernet) -> list[VaultEntry]:
        path = self._vault_path(project_id)
        if not path.is_file():
            return []
        token = path.read_bytes()
        if not token:
            return []
        raw = fernet.decrypt(token)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, list):
            raise SecretStoreError("Password backup data is corrupted.")
        entries: list[VaultEntry] = []
        for item in data:
            if not isinstance(item, dict):
                continue
            entries.append(
                VaultEntry(
                    path=str(item.get("path", "")),
                    lock_id=str(item.get("lock_id", "")),
                    password=str(item.get("password", "")),
                )
            )
        return entries

    def _write_entries(self, project_id: str, fernet: Fernet, entries: list[VaultEntry]) -> None:
        payload = json.dumps([item.as_dict() for item in entries], ensure_ascii=False).encode("utf-8")
        token = fernet.encrypt(payload)
        path = self._vault_path(project_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(token)
        tmp.replace(path)

    def _meta_path(self, project_id: str) -> Path:
        return self._paths.project_secrets_dir(project_id) / _META_FILE

    def _vault_path(self, project_id: str) -> Path:
        return self._paths.project_secrets_dir(project_id) / _VAULT_FILE

    def _read_meta(self, project_id: str) -> dict[str, str]:
        try:
            data = json.loads(self._meta_path(project_id).read_text(encoding="utf-8"))
        except OSError as exc:
            raise SecretStoreError("Unable to read password backup metadata.") from exc
        except json.JSONDecodeError as exc:
            raise SecretStoreError("Password backup metadata is corrupted.") from exc
        if not isinstance(data, dict) or "salt" not in data or "verifier" not in data:
            raise SecretStoreError("Password backup metadata is corrupted.")
        return data

    def _write_meta(self, project_id: str, meta: dict[str, str]) -> None:
        path = self._meta_path(project_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(meta), encoding="utf-8")
