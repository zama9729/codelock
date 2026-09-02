from __future__ import annotations

from codelock.policy.evaluator import evaluate_rules
from codelock.policy.models import Decision, Policy, ProtectionMode, ProtectionRule
from codelock.protection.rules import compute_specificity, pattern_matches


def _policy(*pairs: tuple[str, str]) -> Policy:
    rules = []
    for index, (path, mode) in enumerate(pairs):
        rules.append(
            ProtectionRule(
                path=path,
                mode=ProtectionMode.parse(mode),
                source_index=index,
                specificity=compute_specificity(path),
            )
        )
    return Policy(version=1, rules=rules)


def test_warn_decision() -> None:
    result = evaluate_rules(_policy(("src/components/**", "warn")), "src/components/Button.tsx")
    assert result.decision is Decision.WARN


def test_password_without_session() -> None:
    result = evaluate_rules(_policy(("src/payroll/**", "password")), "src/payroll/SalaryCalculator.ts")
    assert result.decision is Decision.REQUIRE_PASSWORD


def test_password_with_session() -> None:
    result = evaluate_rules(
        _policy(("src/payroll/**", "password")),
        "src/payroll/SalaryCalculator.ts",
        has_valid_session=True,
        session_kind="temporary_unlock",
    )
    assert result.decision is Decision.ALLOW
    assert result.authorized is True


def test_folder_without_glob_protects_children() -> None:
    assert pattern_matches("src/payroll", "src/payroll/SalaryCalculator.ts")
