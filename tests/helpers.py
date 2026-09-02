from __future__ import annotations

from pathlib import Path


def write_policy(project: Path, text: str) -> Path:
    directory = project / ".codelock"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "policy.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def sample_policy() -> str:
    return """version: 1

rules:
  - path: "src/payroll/**"
    mode: password
  - path: "src/auth/**"
    mode: password
  - path: "src/database/migrations/**"
    mode: block
  - path: "src/components/**"
    mode: allow
"""
