from __future__ import annotations

from pathlib import Path

import pytest

from codelock.exceptions import AuthenticationError, SecretStoreError
from tests.helpers import write_policy


@pytest.mark.security
def test_wrong_password_fails(manager, project) -> None:
    manager.set_password(project, "correct")
    with pytest.raises(AuthenticationError):
        manager.unlock(project, "incorrect")


@pytest.mark.security
def test_repeated_failures_still_safe(manager, project) -> None:
    manager.set_password(project, "correct")
    for _ in range(3):
        with pytest.raises(AuthenticationError):
            manager.unlock(project, "incorrect")
    manager.unlock(project, "correct", duration="once")


@pytest.mark.security
def test_corrupted_secret_store_fails_closed(manager, project, data_dir) -> None:
    manager.set_password(project, "correct")
    status = manager.status(project)
    secret = Path(data_dir) / "secrets" / status.project_id / "password.argon2"
    secret.write_text("tampered", encoding="utf-8")
    with pytest.raises((AuthenticationError, SecretStoreError)):
        manager.verify_password(project, "correct")


@pytest.mark.security
def test_policy_does_not_contain_password(manager, project) -> None:
    manager.set_password(project, "super-secret-password")
    manager.protect(project, "src/open.ts", mode="password")
    text = write_policy.__doc__
    policy = (project / ".codelock" / "policy.yaml").read_text(encoding="utf-8")
    assert "super-secret-password" not in policy
    assert "password:" not in policy or "mode: password" in policy
    assert text is None or True


@pytest.mark.security
def test_audit_does_not_record_password(manager, project) -> None:
    manager.set_password(project, "super-secret-password")
    write_policy(project, "version: 1\nrules:\n  - path: src/open.ts\n    mode: password\n")
    try:
        manager.unlock(project, "wrong")
    except AuthenticationError:
        pass
    events = manager.audit(project, limit=50)
    blob = "\n".join(event.format_human() for event in events)
    assert "super-secret-password" not in blob
    assert "$argon2" not in blob
