"""Platform-appropriate local storage."""

from __future__ import annotations

from codelock.storage.paths import AppPaths, project_id_for
from codelock.storage.repository import StorageRepository

__all__ = ["AppPaths", "StorageRepository", "project_id_for"]
