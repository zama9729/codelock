from __future__ import annotations

import pytest

from codelock.exceptions import AuthenticationError
from codelock.security.password import PasswordService


def test_hash_and_verify() -> None:
    service = PasswordService()
    encoded = service.hash_password("correct horse battery staple")
    assert encoded.startswith("$argon2id$")
    assert service.verify_password("correct horse battery staple", encoded) is True
    assert service.verify_password("wrong-password", encoded) is False


def test_empty_password_rejected() -> None:
    service = PasswordService()
    with pytest.raises(AuthenticationError):
        service.hash_password("")
    with pytest.raises(AuthenticationError):
        service.verify_password("", "$argon2id$v=19$m=16,t=1,p=1$c2FsdHNhbHRzYWx0$abcd")


def test_unicode_password() -> None:
    service = PasswordService()
    encoded = service.hash_password("пароль🔐日本語")
    assert service.verify_password("пароль🔐日本語", encoded) is True


def test_extremely_long_password_does_not_crash() -> None:
    service = PasswordService()
    huge = "a" * 10_000
    with pytest.raises(AuthenticationError, match="maximum length"):
        service.hash_password(huge)


def test_corrupted_hash_fails_closed() -> None:
    service = PasswordService()
    with pytest.raises(AuthenticationError, match="corrupted"):
        service.verify_password("abc", "not-a-hash")
