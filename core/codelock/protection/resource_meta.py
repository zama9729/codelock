"""Protected resource metadata — content hashes, no source storage."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from codelock.storage.paths import AppPaths


class ResourceMetadataStore:
    """Track expected content hashes for external change detection."""

    def __init__(self, paths: AppPaths) -> None:
        self._paths = paths

    def _path(self, project_id: str) -> Path:
        folder = self._paths.root / "resource_meta"
        folder.mkdir(parents=True, exist_ok=True)
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in project_id)
        return folder / f"{safe}.json"

    def _load(self, project_id: str) -> dict[str, str]:
        path = self._path(project_id)
        if not path.is_file():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return {str(k): str(v) for k, v in data.items() if isinstance(k, str) and isinstance(v, str)}

    def _save(self, project_id: str, data: dict[str, str]) -> None:
        self._path(project_id).write_text(json.dumps(data, sort_keys=True), encoding="utf-8")

    @staticmethod
    def hash_bytes(content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()

    @staticmethod
    def hash_text(content: str) -> str:
        return ResourceMetadataStore.hash_bytes(content.encode("utf-8"))

    def get(self, project_id: str, relative_path: str) -> str | None:
        return self._load(project_id).get(relative_path)

    def set(self, project_id: str, relative_path: str, digest: str) -> None:
        data = self._load(project_id)
        data[relative_path] = digest
        self._save(project_id, data)

    def remove(self, project_id: str, relative_path: str) -> None:
        data = self._load(project_id)
        if relative_path in data:
            del data[relative_path]
            self._save(project_id, data)

    def check(self, project_id: str, relative_path: str, content: bytes) -> bool:
        expected = self.get(project_id, relative_path)
        if expected is None:
            return True
        return expected == self.hash_bytes(content)
