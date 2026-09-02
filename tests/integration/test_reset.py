from __future__ import annotations

from tests.helpers import write_policy


def test_reset_removes_password_and_rules(manager, project) -> None:
    manager.set_password(project, "temporary-secret")
    write_policy(project, "version: 1\nrules:\n  - path: src/open.ts\n    mode: password\n")
    assert manager.status(project).has_password is True
    assert manager.status(project).rule_count == 1
    manager.reset(project, password="temporary-secret")
    status = manager.status(project)
    assert status.has_password is False
    assert status.rule_count == 0
    assert status.unlocked is False
