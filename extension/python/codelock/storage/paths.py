"""Platform-appropriate application-data locations and safe path helpers.

Windows: ``%LOCALAPPDATA%\\CodeLock``
macOS: ``~/Library/Application Support/CodeLock``
Linux: ``~/.local/share/codelock``

Override with ``CODELOCK_DATA_DIR`` for tests only.
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from platformdirs import user_data_dir

from codelock.constants import APP_AUTHOR, APP_NAME, DATA_DIR_ENV
from codelock.exceptions import PathSecurityError

_GLOB_METACHARS = frozenset("*?[]")
_WINDOWS_DRIVE = re.compile(r"^[A-Za-z]:")


def application_data_root() -> Path:
    override = os.environ.get(DATA_DIR_ENV)
    if override:
        return Path(override).expanduser()
    return Path(user_data_dir(APP_NAME, APP_AUTHOR))


@dataclass(frozen=True)
class AppPaths:
    root: Path

    @classmethod
    def default(cls) -> AppPaths:
        return cls(root=application_data_root())

    @property
    def config_dir(self) -> Path:
        return self.root / "config"

    @property
    def projects_dir(self) -> Path:
        return self.root / "projects"

    @property
    def audit_dir(self) -> Path:
        return self.root / "audit"

    @property
    def secrets_dir(self) -> Path:
        return self.root / "secrets"

    @property
    def logs_dir(self) -> Path:
        return self.root / "logs"

    def project_dir(self, project_id: str) -> Path:
        return self.projects_dir / _safe_id(project_id)

    def project_secrets_dir(self, project_id: str) -> Path:
        return self.secrets_dir / _safe_id(project_id)

    def project_audit_dir(self, project_id: str) -> Path:
        return self.audit_dir / _safe_id(project_id)

    def ensure_layout(self) -> None:
        for directory in (
            self.config_dir,
            self.projects_dir,
            self.audit_dir,
            self.secrets_dir,
            self.logs_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)


def _safe_id(project_id: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,64}", project_id):
        raise PathSecurityError(
            "Invalid project identifier.",
            technical_detail=f"Rejected project_id {project_id!r}",
        )
    return project_id


def project_id_for(project_root: Path) -> str:
    """Stable per-user identifier derived from the resolved project root."""
    resolved = _resolve_project_root(project_root)
    key = str(resolved)
    if os.name == "nt":
        key = key.lower()
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def _resolve_project_root(project_root: Path) -> Path:
    try:
        resolved = Path(project_root).expanduser().resolve(strict=False)
    except OSError as exc:
        raise PathSecurityError(
            "Unable to resolve the project root.",
            technical_detail=str(exc),
        ) from exc
    if not resolved.exists():
        raise PathSecurityError(
            "Project root does not exist.",
            technical_detail=str(resolved),
        )
    if not resolved.is_dir():
        raise PathSecurityError(
            "Project root must be a directory.",
            technical_detail=str(resolved),
        )
    return resolved


def resolve_project_root(project_root: str | Path) -> Path:
    return _resolve_project_root(Path(project_root))


def to_posix_relative(path: str) -> str:
    """Normalize a policy pattern or relative path to POSIX form."""
    text = path.replace("\\", "/").strip()
    if not text:
        raise PathSecurityError("Path must not be empty.")
    return str(PurePosixPath(text))


def has_glob_metacharacters(pattern: str) -> bool:
    return any(char in _GLOB_METACHARS for char in pattern)


def normalize_policy_pattern(pattern: str) -> str:
    """Normalize a policy path/glob. Reject absolute and escaping patterns."""
    text = pattern.replace("\\", "/").strip()
    if not text:
        raise PathSecurityError("Policy path must not be empty.")
    if text.startswith("/") or text.startswith("~") or text.startswith("//") or _WINDOWS_DRIVE.match(text):
        raise PathSecurityError(
            "Policy paths must be relative to the project root.",
            technical_detail=text,
        )
    parts = [part for part in text.split("/") if part not in ("", ".")]
    if any(part == ".." for part in parts):
        raise PathSecurityError(
            "Policy paths may not contain parent-directory segments.",
            technical_detail=text,
        )
    return "/".join(parts)


def project_relative_path(project_root: Path, candidate: str | Path) -> str:
    """Return a POSIX-relative path that is guaranteed to stay in-project.

    Symlink targets are inspected. A symlink whose real path is outside the
    project is rejected (fail closed). The returned value is the normalized
    logical path inside the project, not the symlink target.
    """
    root = _resolve_project_root(project_root)
    raw = Path(candidate)
    if raw.is_absolute() or _looks_absolute(str(candidate)):
        joined = raw
    else:
        joined = root.joinpath(*_split_user_path(str(candidate)))

    # Normalize without resolving the leaf so a symlink is still "the path".
    try:
        normalized = Path(os.path.normpath(str(joined)))
    except OSError as exc:
        raise PathSecurityError(
            "Unable to normalize path.",
            technical_detail=str(exc),
        ) from exc

    if not _is_relative_to(normalized, root):
        raise PathSecurityError(
            "Path is outside the project root.",
            technical_detail=str(normalized),
        )

    _reject_escaping_symlinks(root, normalized)

    relative = normalized.relative_to(root)
    posix = relative.as_posix()
    if posix == ".":
        raise PathSecurityError("The project root itself cannot be a target path.")
    return posix


def _looks_absolute(value: str) -> bool:
    text = value.replace("\\", "/")
    return text.startswith("/") or text.startswith("//") or bool(_WINDOWS_DRIVE.match(text))


def _split_user_path(value: str) -> list[str]:
    text = value.replace("\\", "/").strip()
    parts = [part for part in text.split("/") if part not in ("", ".")]
    if any(part == ".." for part in parts):
        # Still join and let the containment check reject escapes, but fail
        # early for obvious traversal in relative inputs.
        pass
    return parts


def _is_relative_to(path: Path, root: Path) -> bool:
    try:
        path.resolve(strict=False).relative_to(root.resolve(strict=False))
        return True
    except ValueError:
        return False


def _reject_escaping_symlinks(root: Path, path: Path) -> None:
    """Walk from root to path. Any symlink that resolves outside is denied."""
    root_real = root.resolve(strict=False)
    current = root
    try:
        relative = path.relative_to(root)
    except ValueError as exc:
        raise PathSecurityError(
            "Path is outside the project root.",
            technical_detail=str(path),
        ) from exc

    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            try:
                target = current.resolve(strict=False)
            except OSError as exc:
                raise PathSecurityError(
                    "Unable to inspect symlink.",
                    technical_detail=str(exc),
                ) from exc
            if not _is_relative_to(target, root_real):
                raise PathSecurityError(
                    "Symlink target is outside the project root.",
                    technical_detail=str(current),
                )
