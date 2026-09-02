from __future__ import annotations

import pytest

from codelock.exceptions import AuthenticationError, AuthorizationError
from codelock.policy.models import Decision
from tests.helpers import sample_policy, write_policy


def test_unprotected_file_allow(manager, project) -> None:
    result = manager.evaluate(project, "src/open.ts")
    assert result.decision is Decision.ALLOW


def test_warn_requires_confirmation(manager, project) -> None:
    write_policy(project, "version: 1\nrules:\n  - path: src/components/**\n    mode: warn\n")
    first = manager.evaluate(project, "src/components/Button.tsx")
    assert first.decision is Decision.WARN
    confirmed = manager.evaluate(project, "src/components/Button.tsx", confirmed=True)
    assert confirmed.decision is Decision.ALLOW


def test_password_correct(manager, project) -> None:
    manager.set_password(project, "s3cret-ok")
    manager.protect(project, "src/payroll/SalaryCalculator.ts", mode="password")
    denied = manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
    assert denied.decision is Decision.REQUIRE_PASSWORD
    opened = manager.evaluate(project, "src/payroll/SalaryCalculator.ts", operation="READ")
    assert opened.decision is Decision.REQUIRE_PASSWORD
    manager.unlock(project, "s3cret-ok", duration="15m")
    allowed = manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
    assert allowed.decision is Decision.ALLOW
    assert allowed.authorized is True


def test_password_incorrect(manager, project) -> None:
    manager.set_password(project, "s3cret-ok")
    manager.protect(project, "src/payroll/**", mode="password")
    with pytest.raises(AuthenticationError):
        manager.unlock(project, "nope")
    denied = manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
    assert denied.decision is Decision.REQUIRE_PASSWORD


def test_block_without_bypass(manager, project) -> None:
    write_policy(project, "version: 1\nrules:\n  - path: src/database/migrations/**\n    mode: block\n")
    manager.set_password(project, "s3cret-ok")
    manager.unlock(project, "s3cret-ok", duration="until_close")
    result = manager.evaluate(project, "src/database/migrations/001.sql")
    assert result.decision is Decision.BLOCK


def test_allow_rule(manager, project) -> None:
    write_policy(project, sample_policy())
    result = manager.evaluate(project, "src/components/Button.tsx")
    assert result.decision is Decision.ALLOW


def test_protect_requires_password_first(manager, project) -> None:
    with pytest.raises(AuthorizationError):
        manager.protect(project, "src/auth/**", mode="password")


def test_unprotect_and_change(manager, project) -> None:
    manager.set_password(project, "s3cret-ok")
    manager.protect(project, "src/auth/login.ts", mode="password", password="s3cret-ok")
    manager.change_protection(
        project, "src/auth/login.ts", mode="warn", password="s3cret-ok"
    )
    assert manager.evaluate(project, "src/auth/login.ts").decision is Decision.WARN
    assert manager.unprotect(project, "src/auth/login.ts", password="s3cret-ok") is True
    assert manager.evaluate(project, "src/auth/login.ts").decision is Decision.ALLOW


def test_unprotect_requires_password(manager, project) -> None:
    manager.protect(project, "src/auth/login.ts", mode="password", password="s3cret-ok")
    with pytest.raises(AuthorizationError):
        manager.unprotect(project, "src/auth/login.ts")
    with pytest.raises(AuthenticationError):
        manager.unprotect(project, "src/auth/login.ts", password="wrong")
