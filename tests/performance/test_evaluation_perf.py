from __future__ import annotations

import time

import pytest

from tests.helpers import write_policy


def _rules(count: int) -> str:
    lines = ["version: 1", "rules:"]
    for index in range(count):
        lines.append(f'  - path: "src/tree{index}/**"')
        lines.append("    mode: warn")
    lines.append('  - path: "src/payroll/**"')
    lines.append("    mode: password")
    return "\n".join(lines) + "\n"


@pytest.mark.performance
@pytest.mark.parametrize("count", [10, 100, 1000])
def test_evaluation_stays_fast(manager, project, count: int) -> None:
    write_policy(project, _rules(count))
    manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
    start = time.perf_counter()
    for _ in range(50):
        manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
    elapsed_ms = (time.perf_counter() - start) * 1000 / 50
    assert elapsed_ms < 25, f"Average evaluation {elapsed_ms:.2f}ms is too slow"


@pytest.mark.performance
def test_evaluation_10000_rules(manager, project) -> None:
    write_policy(project, _rules(10000))
    manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
    start = time.perf_counter()
    for _ in range(20):
        manager.evaluate(project, "src/payroll/SalaryCalculator.ts")
    elapsed_ms = (time.perf_counter() - start) * 1000 / 20
    assert elapsed_ms < 150, f"Average evaluation {elapsed_ms:.2f}ms is too slow"
