"""Structured exceptions for the protection engine.

User-facing messages are on ``user_message``. Technical detail is on
``technical_detail`` and is safe to log (never contains secrets).
"""

from __future__ import annotations


class CodeLockError(Exception):
    """Base error for all CodeLock failures."""

    def __init__(
        self,
        user_message: str,
        *,
        technical_detail: str | None = None,
        code: str = "CODELOCK_ERROR",
    ) -> None:
        self.user_message = user_message
        self.technical_detail = technical_detail or user_message
        self.code = code
        super().__init__(self.technical_detail)

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "message": self.user_message,
            "detail": self.technical_detail,
        }


class PolicyError(CodeLockError):
    def __init__(self, user_message: str, *, technical_detail: str | None = None) -> None:
        super().__init__(
            user_message,
            technical_detail=technical_detail,
            code="POLICY_ERROR",
        )


class PolicyParseError(PolicyError):
    def __init__(self, user_message: str, *, technical_detail: str | None = None) -> None:
        CodeLockError.__init__(
            self,
            user_message,
            technical_detail=technical_detail,
            code="POLICY_PARSE_ERROR",
        )


class PolicyValidationError(PolicyError):
    def __init__(self, user_message: str, *, technical_detail: str | None = None) -> None:
        CodeLockError.__init__(
            self,
            user_message,
            technical_detail=technical_detail,
            code="POLICY_VALIDATION_ERROR",
        )


class PolicyIntegrityError(PolicyError):
    def __init__(self, user_message: str, *, technical_detail: str | None = None) -> None:
        CodeLockError.__init__(
            self,
            user_message,
            technical_detail=technical_detail,
            code="POLICY_INTEGRITY_ERROR",
        )


class PathSecurityError(CodeLockError):
    def __init__(self, user_message: str, *, technical_detail: str | None = None) -> None:
        super().__init__(
            user_message,
            technical_detail=technical_detail,
            code="PATH_SECURITY_ERROR",
        )


class AuthenticationError(CodeLockError):
    def __init__(self, user_message: str, *, technical_detail: str | None = None) -> None:
        super().__init__(
            user_message,
            technical_detail=technical_detail,
            code="AUTHENTICATION_ERROR",
        )


class AuthorizationError(CodeLockError):
    def __init__(self, user_message: str, *, technical_detail: str | None = None) -> None:
        super().__init__(
            user_message,
            technical_detail=technical_detail,
            code="AUTHORIZATION_ERROR",
        )


class SecretStoreError(CodeLockError):
    def __init__(self, user_message: str, *, technical_detail: str | None = None) -> None:
        super().__init__(
            user_message,
            technical_detail=technical_detail,
            code="SECRET_STORE_ERROR",
        )


class ConfigurationError(CodeLockError):
    def __init__(self, user_message: str, *, technical_detail: str | None = None) -> None:
        super().__init__(
            user_message,
            technical_detail=technical_detail,
            code="CONFIGURATION_ERROR",
        )


class EngineError(CodeLockError):
    def __init__(self, user_message: str, *, technical_detail: str | None = None) -> None:
        super().__init__(
            user_message,
            technical_detail=technical_detail,
            code="ENGINE_ERROR",
        )


class FailClosedError(CodeLockError):
    """Raised or returned when the engine must deny because it cannot decide safely."""

    def __init__(self, user_message: str, *, technical_detail: str | None = None) -> None:
        super().__init__(
            user_message,
            technical_detail=technical_detail,
            code="FAIL_CLOSED",
        )
