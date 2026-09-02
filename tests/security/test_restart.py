from __future__ import annotations

from codelock.policy.models import Decision
from codelock.protection.manager import ProtectionManager
from codelock.storage.paths import AppPaths
from tests.helpers import write_policy


def test_policy_survives_engine_restart(data_dir, project) -> None:
    first = ProtectionManager(AppPaths(root=data_dir))
    write_policy(project, "version: 1\nrules:\n  - path: src/open.ts\n    mode: block\n")
    blocked = first.evaluate(project, "src/open.ts")
    assert blocked.decision is Decision.BLOCK

    second = ProtectionManager(AppPaths(root=data_dir))
    still_blocked = second.evaluate(project, "src/open.ts")
    assert still_blocked.decision is Decision.BLOCK


def test_temporary_unlock_cleared_on_restart(data_dir, project) -> None:
    first = ProtectionManager(AppPaths(root=data_dir))
    first.protect(project, "src/open.ts", mode="password", password="restart-pass")
    first.unlock(project, "restart-pass", path="src/open.ts", duration="until_close")
    assert first.evaluate(project, "src/open.ts").decision is Decision.ALLOW

    second = ProtectionManager(AppPaths(root=data_dir))
    after_restart = second.evaluate(project, "src/open.ts")
    assert after_restart.decision is Decision.REQUIRE_PASSWORD


def test_password_hashes_survive_restart(data_dir, project) -> None:
    first = ProtectionManager(AppPaths(root=data_dir))
    first.protect(project, "src/open.ts", mode="password", password="persist-pass")
    lock_id = first.status(project).rules[0]["lock_id"]

    second = ProtectionManager(AppPaths(root=data_dir))
    second.unlock(project, "persist-pass", path="src/open.ts", duration="until_close")
    assert second.evaluate(project, "src/open.ts").decision is Decision.ALLOW
    assert lock_id
