from __future__ import annotations

from codelock.policy.models import Decision
from tests.helpers import write_policy


def test_block_never_becomes_allow_on_unknown_action(manager, project) -> None:
    write_policy(project, "version: 1\nrules:\n  - path: src/open.ts\n    mode: block\n")
    result = manager.evaluate(project, "src/open.ts", operation="LOCK")
    assert result.decision is Decision.FAIL_CLOSED
    assert result.fail_closed is True


def test_password_never_becomes_allow_without_auth(manager, project) -> None:
    manager.set_password(project, "correct-horse")
    manager.protect(project, "src/open.ts", mode="password")
    denied = manager.evaluate(project, "src/open.ts")
    assert denied.decision is Decision.REQUIRE_PASSWORD
    assert denied.authorized is False


def test_expired_session_cannot_authorize(manager, project) -> None:
    manager.set_password(project, "correct-horse")
    manager.protect(project, "src/open.ts", mode="password")
    manager.unlock(project, "correct-horse", duration="once")
    first = manager.evaluate(project, "src/open.ts")
    assert first.decision is Decision.ALLOW
    second = manager.evaluate(project, "src/open.ts")
    assert second.decision is Decision.REQUIRE_PASSWORD


def test_project_a_cannot_authorize_project_b(manager, project, tmp_path) -> None:
    other = tmp_path / "other-project"
    (other / "src").mkdir(parents=True)
    (other / "src" / "open.ts").write_text("x\n")
    manager.set_password(project, "alpha")
    manager.protect(project, "src/open.ts", mode="password")
    manager.set_password(other, "beta")
    manager.protect(other, "src/open.ts", mode="password")
    manager.unlock(project, "alpha", duration="until_close")
    outsider = manager.evaluate(other, "src/open.ts")
    assert outsider.decision is Decision.REQUIRE_PASSWORD
    still = manager.evaluate(project, "src/open.ts")
    assert still.decision is Decision.ALLOW


def test_path_traversal_fail_closed(manager, project) -> None:
    result = manager.evaluate(project, "../../secret.py")
    assert result.decision is Decision.FAIL_CLOSED


def test_unknown_action_fail_closed(manager, project) -> None:
    result = manager.evaluate(project, "src/open.ts", operation="explode")
    assert result.decision is Decision.FAIL_CLOSED


def test_simulator_matches_evaluate(manager, project) -> None:
    write_policy(
        project,
        """
version: 1
rules:
  - path: src/**
    mode: allow
  - path: src/payroll/**
    mode: password
  - path: src/payroll/SalaryCalculator.ts
    mode: block
""",
    )
    path = "src/payroll/SalaryCalculator.ts"
    assert manager.simulate(project, path, action="edit").decision is manager.evaluate(
        project, path, operation="EDIT"
    ).decision


def test_scoped_unlock_does_not_unlock_other_files(manager, project) -> None:
    manager.protect(project, "src/open.ts", mode="password", password="one")
    manager.protect(project, "src/auth/login.ts", mode="password", password="two")
    manager.unlock(project, "one", path="src/open.ts", duration="until_close")
    assert manager.evaluate(project, "src/open.ts").decision is Decision.ALLOW
    assert manager.evaluate(project, "src/auth/login.ts").decision is Decision.REQUIRE_PASSWORD
