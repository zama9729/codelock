from __future__ import annotations

import os
from pathlib import Path

import pytest

from codelock.ipc.client import InProcessClient
from codelock.ipc.server import EngineServer
from codelock.protection.manager import ProtectionManager
from codelock.storage.paths import AppPaths


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "codelock-data"
    root.mkdir()
    monkeypatch.setenv("CODELOCK_DATA_DIR", str(root))
    return root


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "workspace"
    (root / "src" / "payroll").mkdir(parents=True)
    (root / "src" / "auth").mkdir(parents=True)
    (root / "src" / "database" / "migrations").mkdir(parents=True)
    (root / "src" / "components").mkdir(parents=True)
    (root / "src" / "payroll" / "SalaryCalculator.ts").write_text("export const x = 1;\n")
    (root / "src" / "auth" / "login.ts").write_text("export const y = 1;\n")
    (root / "src" / "database" / "migrations" / "001.sql").write_text("SELECT 1;\n")
    (root / "src" / "components" / "Button.tsx").write_text("export const B = 1;\n")
    (root / "src" / "open.ts").write_text("export const z = 1;\n")
    return root


@pytest.fixture
def manager(data_dir: Path) -> ProtectionManager:
    return ProtectionManager(AppPaths(root=data_dir))


@pytest.fixture
def client(manager: ProtectionManager) -> InProcessClient:
    return InProcessClient(EngineServer(manager))


