from __future__ import annotations

import json

import pytest

from codelock.exceptions import ConfigurationError
from codelock.storage.paths import AppPaths
from codelock.storage.repository import StorageRepository


def test_settings_round_trip(data_dir, project) -> None:
    repo = StorageRepository(AppPaths(root=data_dir))
    repo.save_settings({"diagnostic_mode": True, "fail_closed": True})
    assert repo.load_settings()["diagnostic_mode"] is True
    meta = repo.register_project(project)
    assert meta.project_id
    again = repo.register_project(project)
    assert again.project_id == meta.project_id


def test_corrupt_settings_fail_closed(data_dir) -> None:
    repo = StorageRepository(AppPaths(root=data_dir))
    path = repo.paths.config_dir / "settings.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConfigurationError):
        repo.load_settings()


def test_corrupt_project_meta(data_dir, project) -> None:
    repo = StorageRepository(AppPaths(root=data_dir))
    meta = repo.register_project(project)
    path = repo.paths.project_dir(meta.project_id) / "meta.json"
    path.write_text(json.dumps({"oops": True}), encoding="utf-8")
    with pytest.raises(ConfigurationError):
        repo._read_meta(path)
