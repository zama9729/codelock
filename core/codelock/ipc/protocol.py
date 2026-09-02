"""JSON-RPC 2.0 framing for local stdio IPC.

Messages are a single JSON object followed by a newline. The engine never
binds a TCP port. Only the parent process that spawned the engine can talk
to it.
"""

from __future__ import annotations

import json
from typing import Any

from codelock.constants import IPC_PROTOCOL, JSONRPC_VERSION, MAX_IPC_BYTES
from codelock.exceptions import EngineError

PROTOCOL_NAME = IPC_PROTOCOL

METHODS = frozenset(
    {
        "evaluate",
        "protect",
        "unprotect",
        "change_protection",
        "set_password",
        "verify_password",
        "unlock",
        "lock",
        "status",
        "audit",
        "policy_validate",
        "simulate",
        "set_policy",
        "clear_password",
        "reset",
        "vault_setup",
        "vault_status",
        "vault_unlock",
        "vault_export",
        "vault_view",
        "resource_state",
        "list_policies",
        "delete_policy",
        "update_policy",
        "security_status",
        "recovery_generate",
        "recovery_setup",
        "recovery_status",
        "recovery_reset_passwords",
        "change_password",
        "restore_policy_integrity",
        "reconcile_external_change",
        "lock_all",
        "read_content",
        "security_check",
        "list_password_groups",
        "version",
        "ping",
    }
)

_REDACT_KEYS = frozenset(
    {
        "password",
        "passwd",
        "secret",
        "token",
        "api_key",
        "authorization",
        "bearer",
        "credential",
        "private_key",
        "hash",
    }
)


def decode_message(line: str) -> dict[str, Any]:
    if len(line.encode("utf-8")) > MAX_IPC_BYTES:
        raise EngineError("IPC message exceeds the maximum allowed size.")
    try:
        payload = json.loads(line)
    except json.JSONDecodeError as exc:
        raise EngineError("Invalid JSON-RPC message.", technical_detail=str(exc)) from exc
    if not isinstance(payload, dict):
        raise EngineError("JSON-RPC message must be an object.")
    if payload.get("jsonrpc") != JSONRPC_VERSION:
        raise EngineError("Unsupported JSON-RPC version.")
    return payload


def encode_response(request_id: object, result: object) -> str:
    return json.dumps(
        {"jsonrpc": JSONRPC_VERSION, "id": request_id, "result": result},
        ensure_ascii=False,
    )


def encode_error(
    request_id: object,
    *,
    code: int,
    message: str,
    data: dict[str, Any] | None = None,
) -> str:
    error: dict[str, Any] = {"code": code, "message": message}
    if data:
        error["data"] = data
    return json.dumps({"jsonrpc": JSONRPC_VERSION, "id": request_id, "error": error}, ensure_ascii=False)


def encode_request(request_id: object, method: str, params: dict[str, Any] | None = None) -> str:
    payload: dict[str, Any] = {
        "jsonrpc": JSONRPC_VERSION,
        "id": request_id,
        "method": method,
    }
    if params:
        payload["params"] = params
    return json.dumps(payload, ensure_ascii=False)


def redact_params(params: dict[str, Any] | None) -> dict[str, Any]:
    if not params:
        return {}
    return {key: ("[redacted]" if key.lower() in _REDACT_KEYS else value) for key, value in params.items()}
