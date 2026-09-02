from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from codelock.policy.models import Decision
from tests.helpers import write_policy


def test_parallel_evaluations_are_deterministic(manager, project) -> None:
    write_policy(
        project,
        """
version: 1
rules:
  - path: src/payroll/**
    mode: password
""",
    )

    def run(_index: int):
        return manager.evaluate(project, "src/payroll/salary.py")

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(run, range(40)))

    assert {item.decision for item in results} == {Decision.REQUIRE_PASSWORD}
    assert all(item.authorized is False for item in results)


def test_parallel_wrong_passwords_do_not_unlock(manager, project) -> None:
    manager.protect(project, "src/payroll/salary.py", mode="password", password="only-this")

    def attempt(_index: int) -> bool:
        try:
            manager.unlock(project, "wrong-password", path="src/payroll/salary.py", duration="once")
            return True
        except Exception:
            return False

    with ThreadPoolExecutor(max_workers=4) as pool:
        unlocked = list(pool.map(attempt, range(12)))

    assert not any(unlocked)
    denied = manager.evaluate(project, "src/payroll/salary.py")
    assert denied.decision is Decision.REQUIRE_PASSWORD
