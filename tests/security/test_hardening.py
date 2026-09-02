"""Security hardening tests — recovery, integrity, persistence, provenance."""
from __future__ import annotations

import pytest

from codelock.exceptions import AuthenticationError, PolicyIntegrityError
from codelock.policy.models import Decision
from codelock.protection.manager import ProtectionManager
from codelock.security.recovery import RecoveryService
from codelock.storage.paths import AppPaths
from tests.helpers import write_policy


def test_recovery_key_setup_and_reset(manager, project) -> None:
    key = RecoveryService.generate_key()
    manager.recovery_setup(project, key)
    assert manager.recovery_status(project)["configured"] is True
    manager.protect(project, "src/auth/login.ts", mode="password", password="old-secret")
    manager.recovery_reset_passwords(project, key, "new-secret")
    with pytest.raises(AuthenticationError):
        manager.unlock(project, "old-secret", path="src/auth/login.ts")
    manager.unlock(project, "new-secret", path="src/auth/login.ts", duration="once")
    assert manager.evaluate(project, "src/auth/login.ts").decision is Decision.ALLOW


def test_recovery_wrong_key_rejected(manager, project) -> None:
    key = RecoveryService.generate_key()
    manager.recovery_setup(project, key)
    with pytest.raises(AuthenticationError):
        manager.recovery_reset_passwords(project, "WRONG-KEY-WRONG-KEY", "new-secret")


def test_policy_integrity_detects_tampering(manager, project) -> None:
    manager.protect(project, "src/open.ts", mode="block")
    policy_path = project / ".codelock" / "policy.yaml"
    text = policy_path.read_text(encoding="utf-8").replace("block", "allow")
    policy_path.write_text(text, encoding="utf-8")
    with pytest.raises(PolicyIntegrityError):
        manager.evaluate(project, "src/open.ts")


def test_policy_integrity_restore(manager, project) -> None:
    manager.protect(project, "src/open.ts", mode="block")
    policy_path = project / ".codelock" / "policy.yaml"
    policy_path.write_text("version: 1\nrules:\n  - path: src/open.ts\n    mode: allow\n", encoding="utf-8")
    with pytest.raises(PolicyIntegrityError):
        manager.evaluate(project, "src/open.ts")
    manager.restore_policy_integrity(project)
    assert manager.evaluate(project, "src/open.ts").decision is Decision.ALLOW


def test_persistent_session_survives_restart(data_dir, project) -> None:
    first = ProtectionManager(AppPaths(root=data_dir))
    first.protect(project, "src/open.ts", mode="password", password="persist-pass")
    first.unlock(project, "persist-pass", path="src/open.ts", duration="30m")
    assert first.evaluate(project, "src/open.ts").decision is Decision.ALLOW

    second = ProtectionManager(AppPaths(root=data_dir))
    assert second.evaluate(project, "src/open.ts").decision is Decision.ALLOW


def test_until_close_not_persisted(data_dir, project) -> None:
    first = ProtectionManager(AppPaths(root=data_dir))
    first.protect(project, "src/open.ts", mode="password", password="persist-pass")
    first.unlock(project, "persist-pass", path="src/open.ts", duration="until_close")
    second = ProtectionManager(AppPaths(root=data_dir))
    assert second.evaluate(project, "src/open.ts").decision is Decision.REQUIRE_PASSWORD


def test_source_specific_policy(manager, project) -> None:
    write_policy(
        project,
        """
version: 1
rules:
  - path: src/auth/login.ts
    mode: password
    sources:
      human: allow
      ai: password
      external: block
      unknown: block
""",
    )
    human = manager.evaluate(
        project,
        "src/auth/login.ts",
        provenance_source="human",
    )
    ai = manager.evaluate(
        project,
        "src/auth/login.ts",
        provenance_source="ai",
    )
    external = manager.evaluate(
        project,
        "src/auth/login.ts",
        provenance_source="external",
    )
    assert human.decision is Decision.ALLOW
    assert ai.decision is Decision.BLOCK
    assert external.decision is Decision.BLOCK


def test_external_change_reconciliation(manager, project) -> None:
    manager.protect(project, "src/open.ts", mode="password", password="x")
    first = manager.reconcile_external_change(
        project,
        "src/open.ts",
        content="version 1",
        provenance_source="external",
    )
    second = manager.reconcile_external_change(
        project,
        "src/open.ts",
        content="version 2",
        provenance_source="external",
    )
    assert first["changed"] is False
    assert second["changed"] is True
    assert second["provenance_source"] == "external"


def test_change_password(manager, project) -> None:
    manager.set_password(project, "old-pass")
    manager.protect(project, "src/open.ts", mode="password", password="old-pass")
    manager.change_password(project, "old-pass", "new-pass")
    manager.unlock(project, "new-pass", path="src/open.ts", duration="once")
    assert manager.evaluate(project, "src/open.ts").decision is Decision.ALLOW


def test_security_status(manager, project) -> None:
    key = RecoveryService.generate_key()
    manager.recovery_setup(project, key)
    manager.protect(project, "src/open.ts", mode="password", password="secret")
    status = manager.security_status(project)
    assert status["recovery_configured"] is True
    assert status["policy_integrity_verified"] is True
    assert status["offline_mode"] is True
