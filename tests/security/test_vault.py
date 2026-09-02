from __future__ import annotations

import pytest

from codelock.exceptions import AuthenticationError
from codelock.security.password import PasswordService
from codelock.security.vault import PasswordVault
from codelock.storage.paths import AppPaths


@pytest.fixture
def vault(tmp_path) -> PasswordVault:
    paths = AppPaths(root=tmp_path)
    paths.ensure_layout()
    return PasswordVault(paths, PasswordService())


PROJECT = "a1b2c3d4e5f67890"


def test_vault_setup_record_and_view(vault) -> None:
    vault.set_backup_password(PROJECT, "backup-secret")
    vault.record(PROJECT, "src/auth.ts", "abc12345", "lock-pass")
    entries = vault.view_entries(PROJECT, "backup-secret")
    assert len(entries) == 1
    assert entries[0]["path"] == "src/auth.ts"
    assert entries[0]["password"] == "lock-pass"


def test_vault_wrong_backup_password(vault) -> None:
    vault.set_backup_password(PROJECT, "backup-secret")
    with pytest.raises(AuthenticationError):
        vault.view_entries(PROJECT, "wrong")
