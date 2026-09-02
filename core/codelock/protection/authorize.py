"""Central authorization decision engine — single source of truth for access control."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from codelock.policy.evaluator import EvaluationResult, evaluate_rules
from codelock.policy.models import Decision, Policy, ProtectionMode
from codelock.provenance.models import EditSource, ProvenanceContext


class Actor(str, Enum):
    USER = "user"
    AI = "ai"
    TERMINAL = "terminal"
    EXTERNAL = "external"
    UNKNOWN = "unknown"


class AccessAction(str, Enum):
    VIEW = "view"
    EDIT = "edit"
    CREATE = "create"
    DELETE = "delete"
    RENAME = "rename"
    COPY = "copy"
    MOVE = "move"


class AccessResult(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    AUTHENTICATE = "authenticate"
    WARN = "warn"
    DETECT = "detect"


_ACTION_MAP = {
    AccessAction.VIEW: "read",
    AccessAction.EDIT: "edit",
    AccessAction.CREATE: "create",
    AccessAction.DELETE: "delete",
    AccessAction.RENAME: "rename",
    AccessAction.COPY: "edit",
    AccessAction.MOVE: "rename",
}


@dataclass(frozen=True)
class AuthorizationRequest:
    policy: Policy
    relative_path: str
    action: AccessAction
    actor: Actor = Actor.UNKNOWN
    provenance: ProvenanceContext | None = None
    has_valid_session: bool = False
    session_kind: str | None = None
    confirmed: bool = False


@dataclass(frozen=True)
class AuthorizationDecision:
    result: AccessResult
    engine: EvaluationResult
    reason: str

    @property
    def allowed(self) -> bool:
        return self.result is AccessResult.ALLOW


def actor_from_provenance(provenance: ProvenanceContext | None) -> Actor:
    if provenance is None:
        return Actor.UNKNOWN
    if provenance.source is EditSource.AI:
        return Actor.AI
    if provenance.source is EditSource.HUMAN:
        return Actor.USER
    if provenance.source is EditSource.TERMINAL:
        return Actor.TERMINAL
    if provenance.source in {EditSource.EXTERNAL, EditSource.GIT}:
        return Actor.EXTERNAL
    return Actor.UNKNOWN


def authorize(request: AuthorizationRequest) -> AuthorizationDecision:
    """Evaluate policy and return a normalized authorization decision."""
    operation = _ACTION_MAP.get(request.action, "edit")
    provenance = request.provenance
    if provenance is None and request.actor is Actor.AI:
        provenance = ProvenanceContext(source=EditSource.AI)
    elif provenance is None and request.actor is Actor.USER:
        provenance = ProvenanceContext(source=EditSource.HUMAN)

    engine_result = evaluate_rules(
        request.policy,
        request.relative_path,
        action=operation,
        has_valid_session=request.has_valid_session,
        session_kind=request.session_kind,
        provenance=provenance,
    )

    if engine_result.decision is Decision.ALLOW:
        return AuthorizationDecision(
            result=AccessResult.ALLOW,
            engine=engine_result,
            reason=engine_result.reason or "Allowed.",
        )

    if engine_result.decision is Decision.WARN:
        if request.confirmed and request.actor is not Actor.AI:
            return AuthorizationDecision(
                result=AccessResult.ALLOW,
                engine=engine_result,
                reason="User confirmed modification.",
            )
        return AuthorizationDecision(
            result=AccessResult.WARN,
            engine=engine_result,
            reason=engine_result.reason or "Confirmation required.",
        )

    if engine_result.decision is Decision.REQUIRE_PASSWORD:
        if request.actor is Actor.AI:
            return AuthorizationDecision(
                result=AccessResult.DENY,
                engine=engine_result,
                reason="AI and automated agents cannot access password-protected resources.",
            )
        return AuthorizationDecision(
            result=AccessResult.AUTHENTICATE,
            engine=engine_result,
            reason=engine_result.reason or "Password required.",
        )

    if engine_result.decision is Decision.BLOCK:
        return AuthorizationDecision(
            result=AccessResult.DENY,
            engine=engine_result,
            reason=engine_result.reason or "Blocked by protection policy.",
        )

    return AuthorizationDecision(
        result=AccessResult.DENY,
        engine=engine_result,
        reason=engine_result.reason or "Access denied.",
    )
