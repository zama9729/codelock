"""Policy integrity verification — HMAC stored outside the repository."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from pathlib import Path

from codelock.exceptions import PolicyIntegrityError
from codelock.storage.paths import AppPaths

_META = "integrity.json"


class PolicyIntegrityService:
    """Sign and verify policy.yaml using a project key in app data."""

    def __init__(self, paths: AppPaths) -> None:
        self._paths = paths

    def _folder(self, project_id: str) -> Path:
        folder = self._paths.root / "integrity" / project_id
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _key_path(self, project_id: str) -> Path:
        return self._folder(project_id) / "key.bin"

    def _meta_path(self, project_id: str) -> Path:
        return self._folder(project_id) / _META

    def _load_key(self, project_id: str) -> bytes:
        path = self._key_path(project_id)
        if path.is_file():
            return path.read_bytes()
        key = secrets.token_bytes(32)
        path.write_bytes(key)
        return key

    def sign(self, project_id: str, policy_bytes: bytes) -> str:
        digest = hmac.new(self._load_key(project_id), policy_bytes, hashlib.sha256).hexdigest()
        meta = {"algorithm": "hmac-sha256", "digest": digest}
        self._meta_path(project_id).write_text(json.dumps(meta), encoding="utf-8")
        return digest

    def verify(self, project_id: str, policy_bytes: bytes) -> bool:
        meta_path = self._meta_path(project_id)
        if not meta_path.is_file():
            return True
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            expected = str(meta.get("digest", ""))
        except (OSError, json.JSONDecodeError, TypeError):
            raise PolicyIntegrityError(
                "Policy integrity metadata is corrupted.",
            ) from None
        if not expected:
            return True
        actual = hmac.new(self._load_key(project_id), policy_bytes, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, actual)

    def require_valid(self, project_id: str, policy_bytes: bytes) -> None:
        if not self.verify(project_id, policy_bytes):
            raise PolicyIntegrityError(
                "The CodeLock policy has been modified or is no longer trusted.",
            )

    def has_signature(self, project_id: str) -> bool:
        return self._meta_path(project_id).is_file()

    def restore_trusted(self, project_id: str, policy_bytes: bytes) -> str:
        return self.sign(project_id, policy_bytes)
