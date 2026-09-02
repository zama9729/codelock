"""Pre-publish smoke scenarios — password: CodeLock-Test-2026!"""
from __future__ import annotations

import pytest

from codelock.exceptions import AuthenticationError
from codelock.policy.models import Decision

TEST_PASSWORD = "CodeLock-Test-2026!"


def test_smoke_password_protect_unlock_once(manager, project) -> None:
    manager.protect(project, "src/open.ts", mode="password", password=TEST_PASSWORD)
    assert manager.evaluate(project, "src/open.ts").decision is Decision.REQUIRE_PASSWORD
    with pytest.raises(AuthenticationError):
        manager.unlock(project, "wrong-password", path="src/open.ts")
    manager.unlock(project, TEST_PASSWORD, duration="once", path="src/open.ts")
    assert manager.evaluate(project, "src/open.ts").decision is Decision.ALLOW
    assert manager.evaluate(project, "src/open.ts").decision is Decision.REQUIRE_PASSWORD


def test_smoke_folder_covers_children(manager, project) -> None:
    manager.protect(project, "src/payroll", mode="password", password=TEST_PASSWORD)
    assert manager.evaluate(project, "src/payroll/SalaryCalculator.ts").decision is Decision.REQUIRE_PASSWORD


def test_smoke_block_and_delete_policy(manager, project) -> None:
    manager.protect(project, "src/open.ts", mode="block")
    assert manager.evaluate(project, "src/open.ts").decision is Decision.BLOCK
    policies = manager.list_policies(project)
    block = next(p for p in policies if p.get("mode") == "block")
    assert manager.delete_policy(project, str(block["policy_id"])) >= 1
    assert manager.evaluate(project, "src/open.ts").decision is Decision.ALLOW


def test_smoke_warn_mode(manager, project) -> None:
    manager.protect(project, "src/components/Button.tsx", mode="warn")
    assert manager.evaluate(project, "src/components/Button.tsx").decision is Decision.WARN


def test_smoke_simulate(manager, project) -> None:
    manager.protect(project, "src/open.ts", mode="password", password=TEST_PASSWORD)
    result = manager.simulate(project, "src/open.ts", action="edit")
    assert result.decision is Decision.REQUIRE_PASSWORD
