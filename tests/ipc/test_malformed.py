from __future__ import annotations

import json

from codelock.exceptions import EngineError
from codelock.ipc.protocol import decode_message, encode_request
from tests.helpers import write_policy


def test_empty_request_is_rejected(client) -> None:
    payload = json.loads(client.server.handle_line(""))
    assert "error" in payload


def test_invalid_json_is_rejected(client) -> None:
    payload = json.loads(client.server.handle_line("{not json"))
    assert "error" in payload


def test_unknown_method_is_rejected(client) -> None:
    try:
        client.call("not_a_method")
        raise AssertionError("expected failure")
    except EngineError as exc:
        assert "Unknown method" in exc.user_message


def test_oversized_message_is_rejected() -> None:
    huge = "x" * 1_100_000
    try:
        decode_message(huge)
        raise AssertionError("expected failure")
    except EngineError as exc:
        assert "maximum" in exc.user_message.lower()


def test_invalid_path_fail_closed(client, project) -> None:
    write_policy(project, "version: 1\nrules:\n  - path: src/open.ts\n    mode: block\n")
    result = client.call(
        "evaluate",
        {"project_root": str(project), "path": "../../etc/passwd"},
    )
    assert result["decision"] == "fail_closed"
    assert result["fail_closed"] is True


def test_evaluate_unknown_action_fail_closed(client, project) -> None:
    write_policy(project, "version: 1\nrules:\n  - path: src/open.ts\n    mode: block\n")
    result = client.call(
        "evaluate",
        {"project_root": str(project), "path": "src/open.ts", "operation": "PROTECT"},
    )
    assert result["decision"] == "fail_closed"


def test_encode_request_redacts_nothing_in_id() -> None:
    line = encode_request(1, "ping", {})
    assert "ping" in line
