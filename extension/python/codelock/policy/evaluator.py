"""Evaluate an operation against loaded policy and authorization state."""

from __future__ import annotations

from dataclasses import dataclass

from codelock.constants import ALL_ACTIONS
from codelock.policy.models import Decision, Policy, ProtectionMode, ProtectionRule
from codelock.provenance.models import EditSource, ProvenanceContext
from codelock.protection.rules import matching_rules, normalize_action, select_effective_rule


@dataclass(frozen=True)
class EvaluationResult:
    decision: Decision
    mode: ProtectionMode
    matched_rule: ProtectionRule | None
    path: str
    relative_path: str
    reason: str
    authorized: bool = False
    authorization: str | None = None
    fail_closed: bool = False
    policy_name: str = "CodeLock"
    action: str = "edit"
    candidates: tuple[dict[str, object], ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "decision": self.decision.value,
            "mode": self.mode.value,
            "matched_rule": self.matched_rule.as_dict() if self.matched_rule else None,
            "path": self.path,
            "relative_path": self.relative_path,
            "reason": self.reason,
            "authorized": self.authorized,
            "authorization": self.authorization,
            "fail_closed": self.fail_closed,
            "policy_name": self.policy_name,
            "action": self.action,
            "candidates": list(self.candidates),
            "explanation": self.explanation(),
        }

    def explanation(self) -> str:
        parts = [
            f"File:\n{self.relative_path}",
            f"Policy:\n{self.policy_name}",
        ]
        if self.matched_rule:
            parts.append(f"Rule:\n{self.matched_rule.path}")
        parts.extend(
            [
                f"Action:\n{self.action.upper()}",
                f"Decision:\n{self.decision.value.upper()}",
            ]
        )
        if self.reason:
            parts.append(f"Reason:\n{self.reason}")
        return "\n\n".join(parts        )


def _is_automated_edit(provenance: ProvenanceContext | None) -> bool:
    return provenance is not None and provenance.source is EditSource.AI


def evaluate_rules(
    policy: Policy,
    relative_path: str,
    *,
    action: str = "edit",
    has_valid_session: bool = False,
    session_kind: str | None = None,
    provenance: ProvenanceContext | None = None,
) -> EvaluationResult:
    """Decide what should happen for a path+action. BLOCK cannot be bypassed by unlock."""
    wanted = normalize_action(action)
    if wanted not in ALL_ACTIONS:
        return EvaluationResult(
            decision=Decision.FAIL_CLOSED,
            mode=ProtectionMode.BLOCK,
            matched_rule=None,
            path=relative_path,
            relative_path=relative_path,
            reason="Unknown or unsupported action. CodeLock did not authorize this operation.",
            fail_closed=True,
            policy_name=policy.name,
            action=wanted,
        )
    if not policy.enabled:
        return EvaluationResult(
            decision=Decision.ALLOW,
            mode=ProtectionMode.ALLOW,
            matched_rule=None,
            path=relative_path,
            relative_path=relative_path,
            reason="The project policy is disabled.",
            policy_name=policy.name,
            action=wanted,
        )

    candidates = matching_rules(policy.rules, relative_path, wanted)
    rule = select_effective_rule(policy.rules, relative_path, wanted)
    candidate_dicts = tuple(item.as_dict() for item in candidates)

    if rule is None:
        return EvaluationResult(
            decision=Decision.ALLOW,
            mode=ProtectionMode.ALLOW,
            matched_rule=None,
            path=relative_path,
            relative_path=relative_path,
            reason="No enabled protection rule matches this path and action.",
            policy_name=policy.name,
            action=wanted,
            candidates=candidate_dicts,
        )

    source_key = provenance.source.value if provenance else "unknown"
    mode = rule.mode_for_source(source_key)
    detail = rule.reason or f"Matched rule is {mode.value.upper()}."

    if _is_automated_edit(provenance) and mode is not ProtectionMode.ALLOW:
        return EvaluationResult(
            decision=Decision.BLOCK,
            mode=ProtectionMode.BLOCK,
            matched_rule=rule,
            path=relative_path,
            relative_path=relative_path,
            reason="AI and automated agents cannot modify protected files.",
            policy_name=policy.name,
            action=wanted,
            candidates=candidate_dicts,
        )

    if mode is ProtectionMode.ALLOW:
        return EvaluationResult(
            decision=Decision.ALLOW,
            mode=mode,
            matched_rule=rule,
            path=relative_path,
            relative_path=relative_path,
            reason=detail if rule.reason else "Matched rule is ALLOW.",
            policy_name=policy.name,
            action=wanted,
            candidates=candidate_dicts,
        )

    if mode is ProtectionMode.BLOCK:
        return EvaluationResult(
            decision=Decision.BLOCK,
            mode=mode,
            matched_rule=rule,
            path=relative_path,
            relative_path=relative_path,
            reason=detail if rule.reason else "Matched rule is BLOCK and cannot be bypassed.",
            policy_name=policy.name,
            action=wanted,
            candidates=candidate_dicts,
        )

    if mode is ProtectionMode.WARN:
        return EvaluationResult(
            decision=Decision.WARN,
            mode=mode,
            matched_rule=rule,
            path=relative_path,
            relative_path=relative_path,
            reason=detail if rule.reason else "Matched rule is WARN; confirmation is required.",
            policy_name=policy.name,
            action=wanted,
            candidates=candidate_dicts,
        )

    if has_valid_session:
        return EvaluationResult(
            decision=Decision.ALLOW,
            mode=mode,
            matched_rule=rule,
            path=relative_path,
            relative_path=relative_path,
            reason="Temporary authorization is active.",
            authorized=True,
            authorization=session_kind or "temporary_unlock",
            policy_name=policy.name,
            action=wanted,
            candidates=candidate_dicts,
        )

    return EvaluationResult(
        decision=Decision.REQUIRE_PASSWORD,
        mode=mode,
        matched_rule=rule,
        path=relative_path,
        relative_path=relative_path,
        reason=detail if rule.reason else "Authorization required.",
        policy_name=policy.name,
        action=wanted,
        candidates=candidate_dicts,
    )
