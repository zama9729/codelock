from __future__ import annotations

from pathlib import Path

import pytest

from codelock.exceptions import AuthenticationError, AuthorizationError
from codelock.storage.content_vault import ContentVault, is_stub_file


def test_encrypt_decrypt_roundtrip(project: Path) -> None:
    target = project / "src" / "secret.ts"
    target.parent.mkdir(parents=True, exist_ok=True)
    original = b"export const apiKey = 'local-only';\n"
    target.write_bytes(original)

    vault = ContentVault(project)
    record = vault.encrypt_resource(
        "src/secret.ts",
        password="file-pass-1",
        lock_id="lock-a",
        source_file=target,
    )

    assert is_stub_file(target)
    assert target.read_bytes().startswith(b"---CODELOCK-PROTECTED---")
    assert vault.is_encrypted("src/secret.ts")
    assert record.content_hash

    plain = vault.decrypt_resource("src/secret.ts", password="file-pass-1")
    assert plain == original

    wrong = pytest.raises(AuthenticationError)
    with wrong:
        vault.decrypt_resource("src/secret.ts", password="wrong")


def test_encrypt_atomic_rollback_on_failure(project: Path, monkeypatch) -> None:
    target = project / "notes.txt"
    original = b"keep me safe"
    target.write_bytes(original)
    vault = ContentVault(project)

    def boom(*_args, **_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(vault, "_save_index", boom)
    with pytest.raises(OSError):
        vault.encrypt_resource("notes.txt", password="pw", lock_id="l1", source_file=target)
    assert target.read_bytes() == original
    assert not vault.is_encrypted("notes.txt")


def test_protect_encrypts_when_read_permission(manager, project) -> None:
    target = project / "src" / "pay.ts"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("const x = 1;\n", encoding="utf-8")

    manager.protect(
        project,
        "src/pay.ts",
        mode="password",
        password="pw-a",
        actions=["read", "edit", "delete", "rename"],
        source="test",
    )

    assert is_stub_file(target)
    vault = ContentVault(project)
    assert vault.is_encrypted("src/pay.ts")

    with pytest.raises(AuthorizationError):
        manager.read_content(project, "src/pay.ts")

    payload = manager.read_content(project, "src/pay.ts", password="pw-a")
    assert payload["encrypted"] is True
    assert "const x = 1" in str(payload["content"])

    manager.unprotect(project, "src/pay.ts", password="pw-a")
    assert target.read_text(encoding="utf-8") == "const x = 1;\n"


def test_different_passwords_per_file(manager, project) -> None:
    a = project / "a.txt"
    b = project / "b.txt"
    a.write_text("A", encoding="utf-8")
    b.write_text("B", encoding="utf-8")

    manager.protect(project, "a.txt", mode="password", password="pass-a", actions=["read", "edit"])
    manager.protect(project, "b.txt", mode="password", password="pass-b", actions=["read", "edit"])

    with pytest.raises(AuthenticationError):
        manager.read_content(project, "a.txt", password="pass-b")

    assert manager.read_content(project, "a.txt", password="pass-a")["content"] == "A"


def test_security_check_reports_encryption(manager, project) -> None:
    target = project / "locked.txt"
    target.write_text("secret", encoding="utf-8")
    manager.protect(project, "locked.txt", mode="password", password="pw", actions=["read", "edit"])

    report = manager.security_check(project)
    assert report["encrypted_count"] == 1
    names = {item["name"] for item in report["checks"] if isinstance(item, dict)}
    assert "encrypted_at_rest" in names
    assert "powershell_limitation" in names
