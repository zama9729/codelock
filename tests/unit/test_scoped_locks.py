from __future__ import annotations

from codelock.policy.models import Decision


def test_independent_passwords_do_not_unlock_each_other(manager, project) -> None:
    manager.protect(project, "src/open.ts", mode="password", password="alpha-pass")
    manager.protect(project, "src/auth/login.ts", mode="password", password="beta-pass")

    manager.unlock(project, "alpha-pass", path="src/open.ts", duration="until_close")
    opened = manager.evaluate(project, "src/open.ts")
    other = manager.evaluate(project, "src/auth/login.ts")
    assert opened.decision is Decision.ALLOW
    assert other.decision is Decision.REQUIRE_PASSWORD

    status = manager.status(project)
    by_path = {rule["path"]: rule for rule in status.rules}
    assert by_path["src/open.ts"]["unlocked"] is True
    assert by_path["src/auth/login.ts"]["unlocked"] is False


def test_folder_lock_shares_one_password(manager, project) -> None:
    manager.protect(project, "src/payroll", mode="password", password="folder-pass")
    manager.unlock(project, "folder-pass", path="src/payroll/SalaryCalculator.ts", duration="until_close")
    result = manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
    assert result.decision is Decision.ALLOW
    outsider = manager.evaluate(project, "src/open.ts")
    assert outsider.decision is Decision.ALLOW


def test_relock_requires_password_again(manager, project) -> None:
    manager.protect(project, "src/open.ts", mode="password", password="keep-out")
    manager.unlock(project, "keep-out", path="src/open.ts", duration="until_close")
    manager.lock(project, path="src/open.ts")
    denied = manager.evaluate(project, "src/open.ts")
    assert denied.decision is Decision.REQUIRE_PASSWORD
