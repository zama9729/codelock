from __future__ import annotations

import pytest

from codelock.exceptions import PolicyParseError, PolicyValidationError
from codelock.policy.models import ProtectionMode
from codelock.policy.parser import PolicyParser
from tests.helpers import write_policy


def test_parses_valid_policy(project) -> None:
    write_policy(
        project,
        """
version: 1
rules:
  - path: src/payroll/**
    mode: password
""",
    )
    policy = PolicyParser().load(project)
    assert policy.version == 1
    assert policy.rules[0].mode is ProtectionMode.PASSWORD
    assert policy.rules[0].path == "src/payroll/**"


def test_missing_policy_is_empty(project) -> None:
    policy = PolicyParser().load(project)
    assert policy.rules == []


def test_corrupted_yaml(project) -> None:
    write_policy(project, "version: [\n  - not: valid")
    with pytest.raises(PolicyParseError):
        PolicyParser().load(project)


def test_unsupported_version(project) -> None:
    write_policy(project, "version: 99\nrules: []\n")
    with pytest.raises(PolicyValidationError, match="Unsupported"):
        PolicyParser().load(project)


def test_invalid_mode(project) -> None:
    write_policy(project, "version: 1\nrules:\n  - path: a\n    mode: explode\n")
    with pytest.raises(PolicyValidationError, match="invalid mode"):
        PolicyParser().load(project)


def test_invalid_path_escape(project) -> None:
    write_policy(project, "version: 1\nrules:\n  - path: ../../secret\n    mode: block\n")
    with pytest.raises(PolicyValidationError, match="invalid path"):
        PolicyParser().load(project)


def test_absolute_path_rejected(project) -> None:
    write_policy(project, "version: 1\nrules:\n  - path: /etc/passwd\n    mode: block\n")
    with pytest.raises(PolicyValidationError):
        PolicyParser().load(project)


def test_secrets_in_policy_rejected() -> None:
    with pytest.raises(PolicyValidationError, match="secrets"):
        PolicyParser().parse_text("version: 1\npassword: hunter2\nrules: []\n")


def test_duplicate_rules_warned() -> None:
    result = PolicyParser().validate_text(
        """
version: 1
rules:
  - path: src/a
    mode: allow
  - path: src/a
    mode: block
"""
    )
    assert result.ok
    assert any(issue.level == "warning" for issue in result.issues)


def test_malformed_rules_type() -> None:
    with pytest.raises(PolicyValidationError):
        PolicyParser().parse_text("version: 1\nrules: nope\n")


def test_empty_file() -> None:
    with pytest.raises(PolicyParseError):
        PolicyParser().parse_text("   \n")
