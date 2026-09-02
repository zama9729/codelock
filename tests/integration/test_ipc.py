from __future__ import annotations

from codelock.exceptions import EngineError
from tests.helpers import write_policy


def test_ipc_evaluate_and_status(client, project) -> None:
    write_policy(
        project,
        "version: 1\nrules:\n  - path: src/payroll/**\n    mode: block\n",
    )
    result = client.call(
        "evaluate",
        {"project_root": str(project), "path": "src/payroll/SalaryCalculator.ts"},
    )
    assert result["decision"] == "block"
    status = client.call("status", {"project_root": str(project)})
    assert status["block_count"] == 1
    version = client.call("version")
    assert version["version"]


def test_ipc_password_never_echoed(client, project) -> None:
    client.call("set_password", {"project_root": str(project), "password": "hidden-value"})
    ok = client.call("verify_password", {"project_root": str(project), "password": "hidden-value"})
    assert ok["ok"] is True
    ping = client.call("ping")
    assert "hidden-value" not in str(ping)


def test_ipc_unknown_method(client) -> None:
    try:
        client.call("explode")
        raise AssertionError("should have failed")
    except EngineError as exc:
        assert "Unknown method" in exc.user_message
