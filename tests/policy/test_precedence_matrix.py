from __future__ import annotations

from pathlib import Path

from tests.helpers import write_policy


def test_exact_beats_folder_beats_broad(manager, project) -> None:
    (project / "src" / "payroll" / "tax.py").write_text("x = 1\n")
    (project / "src" / "ui").mkdir(exist_ok=True)
    (project / "src" / "ui" / "a.py").write_text("x = 1\n")
    write_policy(
        project,
        """
version: 1
rules:
  - path: src/**
    mode: allow
  - path: src/payroll/**
    mode: password
  - path: src/payroll/tax.py
    mode: block
""",
    )
    assert manager.evaluate(project, "src/ui/a.py").decision.value == "allow"
    assert manager.evaluate(project, "src/payroll/SalaryCalculator.ts").decision.value == "require_password"
    assert manager.evaluate(project, "src/payroll/tax.py").decision.value == "block"


def test_disabled_policy_is_ignored(manager, project) -> None:
    write_policy(
        project,
        "version: 1\nenabled: false\nrules:\n  - path: src/open.ts\n    mode: block\n",
    )
    assert manager.evaluate(project, "src/open.ts").decision.value == "allow"
