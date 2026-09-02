from __future__ import annotations

import socket

import pytest

from codelock.policy.models import Decision
from tests.helpers import sample_policy, write_policy


@pytest.mark.offline
def test_core_operations_with_network_disabled(manager, project, monkeypatch) -> None:
    def blocked(*_args, **_kwargs):
        raise OSError("network disabled for offline test")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    manager.set_password(project, "offline-pass")
    write_policy(project, sample_policy())
    assert manager.evaluate(project, "src/open.ts").decision is Decision.ALLOW
    assert manager.evaluate(project, "src/payroll/SalaryCalculator.ts").decision is Decision.REQUIRE_PASSWORD
    manager.unlock(project, "offline-pass", duration="15m")
    assert manager.evaluate(project, "src/payroll/SalaryCalculator.ts").decision is Decision.ALLOW
    manager.lock(project)
    events = manager.audit(project, limit=10)
    assert events
    valid = manager.validate_policy(project)
    assert valid.ok is True
    status = manager.status(project)
    assert status.rule_count == 4
