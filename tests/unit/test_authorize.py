from __future__ import annotations

from codelock.policy.models import Decision, Policy, ProtectionMode, ProtectionRule
from codelock.protection.authorize import (
    AccessAction,
    AccessResult,
    Actor,
    AuthorizationRequest,
    authorize,
)
from codelock.provenance.models import EditSource, ProvenanceContext


def _policy() -> Policy:
    return Policy(
        version=1,
        rules=[
            ProtectionRule(
                path="src/secret.ts",
                mode=ProtectionMode.PASSWORD,
                source_index=0,
                specificity=1,
                actions=("read", "edit", "delete", "rename"),
                lock_id="lock1",
            )
        ],
    )


def test_authorize_ai_password_denied() -> None:
    decision = authorize(
        AuthorizationRequest(
            policy=_policy(),
            relative_path="src/secret.ts",
            action=AccessAction.VIEW,
            actor=Actor.AI,
            provenance=ProvenanceContext(source=EditSource.AI),
        )
    )
    assert decision.result is AccessResult.DENY
    assert decision.engine.decision is Decision.REQUIRE_PASSWORD


def test_authorize_warn_confirmed_human() -> None:
    policy = Policy(
        version=1,
        rules=[
            ProtectionRule(
                path="src/warn.ts",
                mode=ProtectionMode.WARN,
                source_index=0,
                specificity=1,
                actions=("edit",),
            )
        ],
    )
    pending = authorize(
        AuthorizationRequest(
            policy=policy,
            relative_path="src/warn.ts",
            action=AccessAction.EDIT,
            actor=Actor.USER,
        )
    )
    assert pending.result is AccessResult.WARN

    allowed = authorize(
        AuthorizationRequest(
            policy=policy,
            relative_path="src/warn.ts",
            action=AccessAction.EDIT,
            actor=Actor.USER,
            confirmed=True,
        )
    )
    assert allowed.result is AccessResult.ALLOW
