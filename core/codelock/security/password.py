"""Argon2id password hashing. Never logs or returns plaintext."""

from __future__ import annotations

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHash, VerificationError, VerifyMismatchError

from codelock.constants import (
    ARGON2_HASH_LEN,
    ARGON2_MEMORY_COST_KIB,
    ARGON2_PARALLELISM,
    ARGON2_SALT_LEN,
    ARGON2_TIME_COST,
    PASSWORD_MAX_BYTES,
    PASSWORD_MIN_LENGTH,
)
from codelock.exceptions import AuthenticationError


def _hasher() -> PasswordHasher:
    return PasswordHasher(
        time_cost=ARGON2_TIME_COST,
        memory_cost=ARGON2_MEMORY_COST_KIB,
        parallelism=ARGON2_PARALLELISM,
        hash_len=ARGON2_HASH_LEN,
        salt_len=ARGON2_SALT_LEN,
        type=Type.ID,
    )


class PasswordService:
    """Hash and verify passwords. Callers must drop plaintext after use."""

    def __init__(self) -> None:
        self._hasher = _hasher()

    def validate_candidate(self, password: str) -> None:
        if password is None:
            raise AuthenticationError("Password is required.")
        if not isinstance(password, str):
            raise AuthenticationError("Password is required.")
        if len(password) < PASSWORD_MIN_LENGTH or password == "":
            raise AuthenticationError("Password must not be empty.")
        encoded = password.encode("utf-8")
        if len(encoded) > PASSWORD_MAX_BYTES:
            raise AuthenticationError(
                f"Password exceeds the maximum length of {PASSWORD_MAX_BYTES} bytes."
            )

    def hash_password(self, password: str) -> str:
        """Return an Argon2id encoded hash. The hash is not a secret to log either."""
        self.validate_candidate(password)
        return self._hasher.hash(password)

    def verify_password(self, password: str, encoded_hash: str) -> bool:
        """Constant-time verification via argon2-cffi. Returns False on mismatch.

        Raises AuthenticationError for empty/oversized input or a corrupted hash.
        Never includes the password in the exception.
        """
        self.validate_candidate(password)
        if not encoded_hash or not isinstance(encoded_hash, str):
            raise AuthenticationError(
                "Stored password data is missing or unreadable.",
            )
        if not encoded_hash.startswith("$argon2"):
            raise AuthenticationError(
                "Stored password data is corrupted.",
                technical_detail="Hash prefix is not Argon2.",
            )
        try:
            ok = self._hasher.verify(encoded_hash, password)
        except VerifyMismatchError:
            return False
        except InvalidHash as exc:
            raise AuthenticationError(
                "Stored password data is corrupted.",
                technical_detail="Argon2 hash could not be parsed.",
            ) from exc
        except VerificationError as exc:
            raise AuthenticationError(
                "Password verification failed.",
                technical_detail="Argon2 verification error.",
            ) from exc
        return bool(ok)
