from __future__ import annotations

from codelock.exceptions import AuthenticationError, PolicyParseError
from codelock.protection.manager import describe_error


def test_describe_error_hides_unexpected_internals() -> None:
    payload = describe_error(RuntimeError("boom with token=abc"))
    assert payload["code"] == "ENGINE_ERROR"
    assert "token=abc" not in payload["detail"]
    assert payload["detail"] == "RuntimeError"


def test_structured_error_dict() -> None:
    err = AuthenticationError("Incorrect password.")
    data = err.to_dict()
    assert data["code"] == "AUTHENTICATION_ERROR"
    assert "password" in data["message"].lower() or "Incorrect" in data["message"]


def test_parse_error_code() -> None:
    err = PolicyParseError("Policy file is not valid YAML.")
    assert err.code == "POLICY_PARSE_ERROR"
