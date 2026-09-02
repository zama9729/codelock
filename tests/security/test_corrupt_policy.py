from __future__ import annotations

from codelock.policy.models import Decision
from tests.helpers import write_policy


def test_corrupt_yaml_fail_closed(manager, project) -> None:
    path = project / ".codelock" / "policy.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{ this is not valid: [", encoding="utf-8")
    result = manager.evaluate(project, "src/open.ts")
    assert result.decision is Decision.FAIL_CLOSED
    assert result.fail_closed is True


def test_unknown_policy_version_fail_closed(manager, project) -> None:
    write_policy(project, "version: 99\nrules: []\n")
    result = manager.evaluate(project, "src/open.ts")
    assert result.decision is Decision.FAIL_CLOSED


def test_empty_policy_file_fail_closed(manager, project) -> None:
    path = project / ".codelock" / "policy.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("   \n", encoding="utf-8")
    result = manager.evaluate(project, "src/open.ts")
    assert result.decision is Decision.FAIL_CLOSED
