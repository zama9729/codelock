"""Paths that must never be encrypted or stub-replaced by CodeLock."""

from __future__ import annotations

# Exact basenames (case-insensitive on Windows handled in matcher).
DENY_BASENAMES = frozenset(
    {
        "readme.md",
        "changelog.md",
        "license",
        "license.md",
        "license.txt",
        "copying",
        "package.json",
        "package-lock.json",
        "pyproject.toml",
        "setup.py",
        "cargo.toml",
        "go.mod",
        ".gitignore",
        ".gitattributes",
    }
)

# Relative path prefixes that must never be protected (repository / marketplace safety).
DENY_PREFIXES = (
    "extension/",
    ".git/",
    "node_modules/",
    ".codelock/",
    ".vscode/",
    ".cursor/",
)


def is_protection_denied(relative_path: str) -> bool:
    """Return True if CodeLock must refuse to protect or encrypt this path."""
    rel = relative_path.replace("\\", "/").strip().lstrip("/")
    lower = rel.lower()
    base = lower.rsplit("/", 1)[-1]
    if base in DENY_BASENAMES:
        return True
    for prefix in DENY_PREFIXES:
        if lower == prefix.rstrip("/") or lower.startswith(prefix):
            return True
    return False


def protection_denied_reason(relative_path: str) -> str:
    rel = relative_path.replace("\\", "/").lstrip("/")
    if rel.lower().startswith("extension/"):
        return (
            "CodeLock cannot protect extension marketplace files. "
            "The extension README and package metadata must remain readable."
        )
    if rel.lower().endswith("readme.md"):
        return (
            "CodeLock cannot replace repository README files with encrypted stubs. "
            "Protect a different path or use Advanced Rules on non-documentation files."
        )
    return "This path is excluded from CodeLock protection to prevent accidental loss of project metadata."
