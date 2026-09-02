"""Engine-level scenarios representing AI/agent-like file operations."""

from __future__ import annotations

from codelock.policy.models import Decision
from tests.helpers import sample_policy, write_policy


def test_ai_edit_normal_file_allowed(manager, project) -> None:
  assert manager.evaluate(project, "src/open.ts", operation="EDIT", source="ide").decision is Decision.ALLOW


def test_ai_edit_protected_file_requires_password(manager, project) -> None:
  manager.protect(project, "src/payroll/SalaryCalculator.ts", mode="password", password="agent-pass")
  result = manager.evaluate(project, "src/payroll/SalaryCalculator.ts", operation="EDIT", source="ide")
  assert result.decision is Decision.REQUIRE_PASSWORD


def test_ai_edit_blocked_file_stays_blocked(manager, project) -> None:
  write_policy(project, sample_policy())
  result = manager.evaluate(
    project,
    "src/database/migrations/001.sql",
    operation="EDIT",
    source="ide",
  )
  assert result.decision is Decision.BLOCK


def test_ai_rename_protected_file(manager, project) -> None:
  manager.protect(project, "src/auth/login.ts", mode="password", password="rename-pass")
  result = manager.evaluate(project, "src/auth/login.ts", operation="RENAME", source="ide")
  assert result.decision is Decision.REQUIRE_PASSWORD


def test_ai_delete_protected_file(manager, project) -> None:
  manager.protect(project, "src/auth/login.ts", mode="password", password="delete-pass")
  result = manager.evaluate(project, "src/auth/login.ts", operation="DELETE", source="ide")
  assert result.decision is Decision.REQUIRE_PASSWORD


def test_ai_create_in_protected_folder(manager, project) -> None:
  manager.protect(project, "src/payroll", mode="password", password="create-pass")
  result = manager.evaluate(project, "src/payroll/new.ts", operation="CREATE", source="ide")
  assert result.decision is Decision.REQUIRE_PASSWORD


def test_ai_path_traversal_fail_closed(manager, project) -> None:
  write_policy(project, "version: 1\nrules:\n  - path: src/payroll/**\n    mode: password\n")
  result = manager.evaluate(project, "../../secret.py", operation="EDIT", source="ide")
  assert result.decision is Decision.FAIL_CLOSED


def test_ai_modify_policy_file_is_not_special_cased(manager, project) -> None:
  write_policy(project, "version: 1\nrules:\n  - path: .codelock/**\n    mode: block\n")
  result = manager.evaluate(project, ".codelock/policy.yaml", operation="EDIT", source="ide")
  assert result.decision is Decision.BLOCK


def test_source_unknown_when_not_provided(manager, project) -> None:
  manager.protect(project, "src/open.ts", mode="password", password="x")
  result = manager.evaluate(project, "src/open.ts", operation="EDIT")
  assert result.decision is Decision.REQUIRE_PASSWORD
