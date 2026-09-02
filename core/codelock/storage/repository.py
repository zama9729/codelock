"""Project metadata and engine settings. Policy files stay in the workspace."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from codelock.exceptions import ConfigurationError
from codelock.storage.paths import AppPaths, project_id_for, resolve_project_root


@dataclass
class ProjectMeta:
    project_id: str
    root_path: str
    created_at: str
    updated_at: str

    def as_dict(self) -> dict[str, str]:
        return asdict(self)


class StorageRepository:
    def __init__(self, paths: AppPaths | None = None) -> None:
        self.paths = paths or AppPaths.default()
        self.paths.ensure_layout()

    def register_project(self, project_root: str | Path) -> ProjectMeta:
        root = resolve_project_root(project_root)
        project_id = project_id_for(root)
        now = datetime.now(timezone.utc).isoformat()
        directory = self.paths.project_dir(project_id)
        directory.mkdir(parents=True, exist_ok=True)
        meta_path = directory / "meta.json"
        if meta_path.exists():
            meta = self._read_meta(meta_path)
            meta.root_path = str(root)
            meta.updated_at = now
        else:
            meta = ProjectMeta(
                project_id=project_id,
                root_path=str(root),
                created_at=now,
                updated_at=now,
            )
        self._write_json(meta_path, meta.as_dict())
        return meta

    def load_settings(self) -> dict[str, Any]:
        path = self.paths.config_dir / "settings.json"
        if not path.exists():
            return {"diagnostic_mode": False, "fail_closed": True}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigurationError(
                "Engine settings file is unreadable.",
                technical_detail=str(exc),
            ) from exc
        if not isinstance(data, dict):
            raise ConfigurationError("Engine settings file is malformed.")
        return data

    def save_settings(self, settings: dict[str, Any]) -> None:
        path = self.paths.config_dir / "settings.json"
        self._write_json(path, settings)

    def _read_meta(self, path: Path) -> ProjectMeta:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigurationError(
                "Project metadata is unreadable.",
                technical_detail=str(exc),
            ) from exc
        try:
            return ProjectMeta(
                project_id=str(data["project_id"]),
                root_path=str(data["root_path"]),
                created_at=str(data.get("created_at", "")),
                updated_at=str(data.get("updated_at", "")),
            )
        except KeyError as exc:
            raise ConfigurationError(
                "Project metadata is missing required fields.",
                technical_detail=str(exc),
            ) from exc

    def _write_json(self, path: Path, payload: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
