from __future__ import annotations

import threading

import pytest

from codelock.exceptions import AuthenticationError
from codelock.policy.models import Decision
from codelock.protection.manager import ProtectionManager
from codelock.storage.paths import AppPaths
from tests.helpers import sample_policy, write_policy


def test_scenario_unprotected(manager, project) -> None:
    assert manager.evaluate(project, "src/open.ts").decision is Decision.ALLOW


def test_scenario_warn(manager, project) -> None:
    write_policy(project, "version: 1\nrules:\n  - path: src/components/**\n    mode: warn\n")
    assert manager.evaluate(project, "src/components/Button.tsx").decision is Decision.WARN


def test_scenario_password_correct_and_wrong(manager, project) -> None:
    manager.set_password(project, "ok-pass")
    write_policy(project, sample_policy())
    assert (
        manager.evaluate(project, "src/payroll/SalaryCalculator.ts").decision
        is Decision.REQUIRE_PASSWORD
    )
    with pytest.raises(AuthenticationError):
        manager.unlock(project, "bad-pass")
    manager.unlock(project, "ok-pass", duration="once")
    allowed = manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
    assert allowed.decision is Decision.ALLOW


def test_scenario_cancel_authorization(manager, project) -> None:
    manager.set_password(project, "ok-pass")
    write_policy(project, sample_policy())
    # Cancel is represented as: no unlock call, evaluate stays blocked.
    result = manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
    assert result.decision is Decision.REQUIRE_PASSWORD


def test_scenario_temporary_unlock_and_expiry(manager, project) -> None:
    manager.set_password(project, "ok-pass")
    write_policy(project, sample_policy())
    manager.unlock(project, "ok-pass", duration="5m")
    first = manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
    second = manager.evaluate(project, "src/auth/login.ts")
    assert first.decision is Decision.ALLOW
    assert second.decision is Decision.ALLOW
    session = manager._sessions.get_active(manager.status(project).project_id)
    assert session is not None
    session.expires_monotonic = 0
    after = manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
    assert after.decision is Decision.REQUIRE_PASSWORD


def test_scenario_block(manager, project) -> None:
    write_policy(project, sample_policy())
    result = manager.evaluate(project, "src/database/migrations/001.sql")
    assert result.decision is Decision.BLOCK


def test_scenario_folder_protection(manager, project) -> None:
    manager.set_password(project, "ok-pass")
    manager.protect(project, "src/payroll", mode="password")
    nested = manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
    assert nested.decision is Decision.REQUIRE_PASSWORD


def test_scenario_precedence_exception(manager, project) -> None:
    write_policy(
        project,
        """
version: 1
rules:
  - path: src/**
    mode: allow
  - path: src/payroll/**
    mode: password
""",
    )
    open_file = manager.evaluate(project, "src/open.ts")
    payroll = manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
    assert open_file.decision is Decision.ALLOW
    assert payroll.decision is Decision.REQUIRE_PASSWORD


def test_scenario_restart_engine(manager, project, data_dir) -> None:
    manager.set_password(project, "ok-pass")
    manager.protect(project, "src/auth/**", mode="password")
    manager.unlock(project, "ok-pass", duration="until_close")
    restarted = ProtectionManager(AppPaths(root=data_dir))
    status = restarted.status(project)
    assert any(rule["path"] == "src/auth/**" for rule in status.rules)
    assert status.unlocked is False
    result = restarted.evaluate(project, "src/auth/login.ts")
    assert result.decision is Decision.REQUIRE_PASSWORD


def test_scenario_corrupt_policy_fail_closed(manager, project) -> None:
    write_policy(project, "version: [\nbad")
    result = manager.evaluate(project, "src/open.ts")
    assert result.decision is Decision.FAIL_CLOSED
    assert result.fail_closed is True


def test_scenario_concurrent_operations(manager, project) -> None:
    manager.set_password(project, "ok-pass")
    write_policy(project, sample_policy())
    errors: list[str] = []

    def worker(name: str) -> None:
        try:
            result = manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
            if result.decision not in {Decision.REQUIRE_PASSWORD, Decision.ALLOW}:
                errors.append(f"{name} unexpected {result.decision}")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{name} {type(exc).__name__}")

    threads = [threading.Thread(target=worker, args=(f"t{i}",)) for i in range(8)]
    for thread in threads:
        thread.start()
    manager.unlock(project, "ok-pass", duration="15m")
    for thread in threads:
        thread.join()
    assert errors == []
    final = manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
    assert final.decision is Decision.ALLOW


def test_scenario_multiple_workspaces(manager, tmp_path) -> None:
    a = tmp_path / "proj-a"
    b = tmp_path / "proj-b"
    (a / "src").mkdir(parents=True)
    (b / "src").mkdir(parents=True)
    (a / "src" / "file.ts").write_text("a")
    (b / "src" / "file.ts").write_text("b")
    manager.set_password(a, "aaaa")
    manager.protect(a, "src/file.ts", mode="block")
    assert manager.evaluate(a, "src/file.ts").decision is Decision.BLOCK
    assert manager.evaluate(b, "src/file.ts").decision is Decision.ALLOW


def test_scenario_isolated_data_dirs(project, tmp_path) -> None:
    first = ProtectionManager(AppPaths(root=tmp_path / "user-a"))
    second = ProtectionManager(AppPaths(root=tmp_path / "user-b"))
    first.set_password(project, "user-a-secret")
    assert first.status(project).has_password is True
    assert second.status(project).has_password is False
