from __future__ import annotations

from tests.helpers import write_policy


def test_simulate_explains_effective_rule(manager, project) -> None:
    write_policy(
        project,
        """
version: 1
name: Payroll Protection
rules:
  - path: src/**
    mode: allow
  - path: src/payroll/**
    mode: password
  - path: src/payroll/SalaryCalculator.ts
    mode: block
""",
    )
    blocked = manager.simulate(project, "src/payroll/SalaryCalculator.ts", action="edit")
    assert blocked.decision.value == "block"
    assert blocked.matched_rule is not None
    assert blocked.matched_rule.path.endswith("SalaryCalculator.ts")
    text = blocked.explanation()
    assert "Payroll Protection" in text
    assert "BLOCK" in text
    allowed = manager.simulate(project, "src/open.ts", action="edit")
    assert allowed.decision.value == "allow"
