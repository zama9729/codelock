from __future__ import annotations

from codelock.policy.models import Decision, ProtectionMode
from codelock.policy.parser import PolicyParser
from tests.helpers import write_policy


RICH = """
version: 1
name: Payroll Protection
enabled: true
rules:
  - resources:
      - src/payroll/**
    actions:
      - edit
      - delete
      - rename
    decision: password
  - resources:
      - src/database/migrations/**
    actions:
      - edit
      - delete
    decision: block
  - path: src/tests/**
    mode: allow
"""


def test_parses_resources_and_decision() -> None:
    policy = PolicyParser().parse_text(RICH)
    assert policy.name == "Payroll Protection"
    assert policy.rules[0].mode is ProtectionMode.PASSWORD
    assert "edit" in policy.rules[0].actions
    assert policy.rules[0].resources == ("src/payroll/**",)


def test_legacy_path_mode_still_works() -> None:
    policy = PolicyParser().parse_text("version: 1\nrules:\n  - path: src/a\n    mode: block\n")
    assert policy.rules[0].path == "src/a"
    assert policy.rules[0].mode is ProtectionMode.BLOCK


def test_disabled_policy_is_ignored(manager, project) -> None:
    write_policy(
        project,
        "version: 1\nenabled: false\nrules:\n  - path: src/open.ts\n    mode: block\n",
    )
    result = manager.evaluate(project, "src/open.ts")
    assert result.decision is Decision.ALLOW
    assert "disabled" in result.reason.lower()


def test_action_scope_allows_unlisted_read(manager, project) -> None:
    write_policy(project, RICH)
    read = manager.evaluate(project, "src/payroll/SalaryCalculator.ts", operation="READ")
    edit = manager.evaluate(project, "src/payroll/SalaryCalculator.ts", operation="EDIT")
    assert read.decision is Decision.ALLOW
    assert edit.decision is Decision.REQUIRE_PASSWORD
