from __future__ import annotations

from codelock.audit.logger import AuditLogger
from codelock.audit.models import AuditEvent
from codelock.storage.paths import AppPaths


def test_audit_round_trip(data_dir) -> None:
    logger = AuditLogger(AppPaths(root=data_dir))
    event = AuditEvent.create(
        project_id="abcd1234abcd1234",
        path="src/payroll/SalaryCalculator.ts",
        operation="MODIFY",
        result="BLOCKED",
        mode="password",
        reason="Authorization required",
        extra={"password": "should-never-be-stored", "token": "nope"},
    )
    logger.record(event)
    loaded = logger.query("abcd1234abcd1234", limit=10)
    assert loaded[0].result == "BLOCKED"
    assert loaded[0].reason == "Authorization required"
    assert "password" not in loaded[0].extra
    text = loaded[0].format_human()
    assert "BLOCKED" in text
    assert "should-never-be-stored" not in text
