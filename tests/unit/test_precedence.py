from __future__ import annotations

from codelock.policy.models import Policy, ProtectionMode, ProtectionRule
from codelock.policy.evaluator import evaluate_rules
from codelock.protection.rules import compute_specificity, select_effective_rule


def _rule(path: str, mode: str, index: int) -> ProtectionRule:
    parsed = ProtectionMode.parse(mode)
    return ProtectionRule(
        path=path,
        mode=parsed,
        source_index=index,
        specificity=compute_specificity(path),
    )


def test_more_specific_glob_wins() -> None:
    rules = [
        _rule("src/**", "allow", 0),
        _rule("src/payroll/**", "password", 1),
    ]
    matched = select_effective_rule(rules, "src/payroll/SalaryCalculator.ts")
    assert matched is not None
    assert matched.mode is ProtectionMode.PASSWORD


def test_exact_file_beats_folder() -> None:
    rules = [
        _rule("src/payroll/**", "password", 0),
        _rule("src/payroll/SalaryCalculator.ts", "allow", 1),
    ]
    matched = select_effective_rule(rules, "src/payroll/SalaryCalculator.ts")
    assert matched is not None
    assert matched.mode is ProtectionMode.ALLOW


def test_later_rule_wins_on_tie() -> None:
    rules = [
        _rule("src/auth/**", "warn", 0),
        _rule("src/auth/**", "block", 1),
    ]
    matched = select_effective_rule(rules, "src/auth/login.ts")
    assert matched is not None
    assert matched.mode is ProtectionMode.BLOCK


def test_unmatched_is_allow() -> None:
    policy = Policy(version=1, rules=[_rule("src/payroll/**", "block", 0)])
    result = evaluate_rules(policy, "src/open.ts")
    assert result.decision.value == "allow"
    assert result.matched_rule is None


def test_block_not_bypassed_by_session() -> None:
    policy = Policy(version=1, rules=[_rule("src/database/migrations/**", "block", 0)])
    result = evaluate_rules(policy, "src/database/migrations/001.sql", has_valid_session=True)
    assert result.decision.value == "block"
