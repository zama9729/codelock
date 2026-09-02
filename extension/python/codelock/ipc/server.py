"""Stdio JSON-RPC server. Local process only."""

from __future__ import annotations

import sys
from typing import Any, TextIO

from codelock.constants import MAX_IPC_BYTES
from codelock.exceptions import CodeLockError
from codelock.ipc.protocol import (
    METHODS,
    decode_message,
    encode_error,
    encode_response,
    redact_params,
)
from codelock.logging_config import configure_logging, get_logger
from codelock.protection.manager import ProtectionManager, describe_error


class EngineServer:
    def __init__(self, manager: ProtectionManager | None = None) -> None:
        self.manager = manager or ProtectionManager()
        self._log = get_logger()

    def dispatch(self, method: str, params: dict[str, Any] | None) -> object:
        if method not in METHODS:
            raise CodeLockError(f"Unknown method {method!r}.", code="UNKNOWN_METHOD")
        args = params or {}
        handler = getattr(self, f"_op_{method}")
        return handler(args)

    def handle_line(self, line: str) -> str:
        try:
            message = decode_message(line)
        except CodeLockError as exc:
            return encode_error(None, code=-32700, message=exc.user_message, data=exc.to_dict())
        request_id = message.get("id")
        method = str(message.get("method", ""))
        params = message.get("params") if isinstance(message.get("params"), dict) else {}
        self._log.debug(
            "ipc request",
            extra={"data": {"method": method, "params": redact_params(params)}},
        )
        try:
            result = self.dispatch(method, params)
        except CodeLockError as exc:
            return encode_error(request_id, code=-32000, message=exc.user_message, data=exc.to_dict())
        except Exception as exc:  # noqa: BLE001 — last-resort IPC fence
            payload = describe_error(exc)
            return encode_error(request_id, code=-32603, message=payload["message"], data=payload)
        return encode_response(request_id, result)

    def serve_stdio(self, stdin: TextIO | None = None, stdout: TextIO | None = None) -> None:
        configure_logging(diagnostic=False, stream=sys.stderr)
        incoming = stdin or sys.stdin
        outgoing = stdout or sys.stdout
        for raw in incoming:
            if len(raw) > MAX_IPC_BYTES:
                outgoing.write(
                    encode_error(None, code=-32700, message="IPC message exceeds the maximum allowed size.") + "\n"
                )
                outgoing.flush()
                continue
            line = raw.strip()
            if not line:
                continue
            outgoing.write(self.handle_line(line) + "\n")
            outgoing.flush()

    def _require(self, args: dict[str, Any], *keys: str) -> None:
        missing = [key for key in keys if key not in args or args[key] in (None, "")]
        if missing:
            raise CodeLockError(
                f"Missing required parameter: {', '.join(missing)}.",
                code="INVALID_PARAMS",
            )

    def _op_ping(self, _args: dict[str, Any]) -> dict[str, object]:
        return {"ok": True, "engine": "codelock", "version": self.manager.version()}

    def _op_version(self, _args: dict[str, Any]) -> dict[str, str]:
        return {"version": self.manager.version()}

    def _op_evaluate(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "path")
        result = self.manager.evaluate(
            args["project_root"],
            args["path"],
            operation=str(args.get("operation", "MODIFY")),
            source=str(args.get("source", "unknown")),
            confirmed=bool(args.get("confirmed", False)),
            provenance_source=args.get("provenance_source"),
            provenance_confidence=args.get("provenance_confidence"),
            provenance_session=args.get("provenance_session"),
            provenance_adapter=args.get("provenance_adapter"),
        )
        return result.as_dict()

    def _op_protect(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "path")
        rule = self.manager.protect(
            args["project_root"],
            args["path"],
            mode=str(args.get("mode", "password")),
            source=str(args.get("source", "unknown")),
            password=str(args["password"]) if args.get("password") else None,
            lock_id=str(args["lock_id"]) if args.get("lock_id") else None,
            policy_id=str(args["policy_id"]) if args.get("policy_id") else None,
            policy_name=str(args["policy_name"]) if args.get("policy_name") else None,
            description=str(args["description"]) if args.get("description") else None,
            actions=list(args["actions"]) if args.get("actions") else None,
            group_name=str(args["group_name"]) if args.get("group_name") else None,
        )
        return rule.as_dict()

    def _op_unprotect(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "path")
        removed = self.manager.unprotect(
            args["project_root"],
            args["path"],
            source=str(args.get("source", "unknown")),
            password=str(args["password"]) if args.get("password") else None,
        )
        return {"removed": removed}

    def _op_change_protection(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "path", "mode")
        rule = self.manager.change_protection(
            args["project_root"],
            args["path"],
            mode=str(args["mode"]),
            source=str(args.get("source", "unknown")),
            password=str(args["password"]) if args.get("password") else None,
        )
        return rule.as_dict()

    def _op_set_password(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "password")
        self.manager.set_password(
            args["project_root"],
            str(args["password"]),
            source=str(args.get("source", "unknown")),
        )
        return {"ok": True}

    def _op_verify_password(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "password")
        ok = self.manager.verify_password(args["project_root"], str(args["password"]))
        return {"ok": ok}

    def _op_unlock(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "password")
        return self.manager.unlock(
            args["project_root"],
            str(args["password"]),
            duration=str(args.get("duration", "15m")),
            source=str(args.get("source", "unknown")),
            path=args.get("path"),
        )

    def _op_lock(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root")
        locked = self.manager.lock(
            args["project_root"],
            source=str(args.get("source", "unknown")),
            path=args.get("path"),
        )
        return {"locked": locked}

    def _op_status(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root")
        return self.manager.status(args["project_root"]).as_dict()

    def _op_audit(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root")
        limit = int(args.get("limit", 200))
        events = [
            event.as_dict()
            for event in self.manager.audit(
                args["project_root"],
                limit=limit,
                path_contains=args.get("path_contains"),
                result=args.get("result"),
            )
        ]
        return {"events": events}

    def _op_policy_validate(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root")
        return self.manager.validate_policy(args["project_root"]).as_dict()

    def _op_simulate(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "path")
        result = self.manager.simulate(
            args["project_root"],
            args["path"],
            action=str(args.get("action", "edit")),
        )
        payload = result.as_dict()
        payload["explanation"] = result.explanation()
        return payload

    def _op_set_policy(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "policy")
        policy = args["policy"]
        if not isinstance(policy, dict):
            raise CodeLockError("Policy payload must be an object.", code="INVALID_PARAMS")
        saved = self.manager.set_policy(
            args["project_root"],
            policy,
            source=str(args.get("source", "unknown")),
        )
        return saved.as_dict()

    def _op_clear_password(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root")
        removed = self.manager.clear_password(
            args["project_root"],
            source=str(args.get("source", "unknown")),
        )
        return {"removed": removed}

    def _op_reset(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root")
        return self.manager.reset(
            args["project_root"],
            source=str(args.get("source", "unknown")),
            password=str(args["password"]) if args.get("password") else None,
        )

    def _op_vault_setup(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "backup_password")
        return self.manager.vault_setup(
            args["project_root"],
            str(args["backup_password"]),
            source=str(args.get("source", "unknown")),
        )

    def _op_vault_status(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root")
        return self.manager.vault_status(args["project_root"])

    def _op_vault_unlock(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "backup_password")
        return self.manager.vault_unlock(args["project_root"], str(args["backup_password"]))

    def _op_vault_export(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "backup_password")
        return self.manager.vault_export(args["project_root"], str(args["backup_password"]))

    def _op_vault_view(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "backup_password")
        entries = self.manager.vault_view(args["project_root"], str(args["backup_password"]))
        return {"entries": entries}

    def _op_resource_state(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "path")
        return self.manager.resource_state(args["project_root"], args["path"])

    def _op_list_policies(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root")
        return {"policies": self.manager.list_policies(args["project_root"])}

    def _op_delete_policy(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "policy_id")
        removed = self.manager.delete_policy(
            args["project_root"],
            str(args["policy_id"]),
            source=str(args.get("source", "unknown")),
        )
        return {"removed": removed}

    def _op_update_policy(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "policy_id")
        updated = self.manager.update_policy(
            args["project_root"],
            str(args["policy_id"]),
            policy_name=str(args["policy_name"]) if args.get("policy_name") is not None else None,
            description=str(args["description"]) if args.get("description") is not None else None,
            source=str(args.get("source", "unknown")),
        )
        return {"updated": updated}

    def _op_security_status(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root")
        return self.manager.security_status(args["project_root"])

    def _op_recovery_generate(self, _args: dict[str, Any]) -> dict[str, object]:
        return {"recovery_key": self.manager.recovery_generate()}

    def _op_recovery_setup(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "recovery_key")
        return self.manager.recovery_setup(
            args["project_root"],
            str(args["recovery_key"]),
            source=str(args.get("source", "unknown")),
        )

    def _op_recovery_status(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root")
        return self.manager.recovery_status(args["project_root"])

    def _op_recovery_reset_passwords(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "recovery_key", "new_password")
        return self.manager.recovery_reset_passwords(
            args["project_root"],
            str(args["recovery_key"]),
            str(args["new_password"]),
            source=str(args.get("source", "unknown")),
        )

    def _op_change_password(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "current_password", "new_password")
        return self.manager.change_password(
            args["project_root"],
            str(args["current_password"]),
            str(args["new_password"]),
            source=str(args.get("source", "unknown")),
        )

    def _op_restore_policy_integrity(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root")
        return self.manager.restore_policy_integrity(
            args["project_root"],
            source=str(args.get("source", "unknown")),
        )

    def _op_reconcile_external_change(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "path")
        return self.manager.reconcile_external_change(
            args["project_root"],
            args["path"],
            operation=str(args.get("operation", "EDIT")),
            provenance_source=str(args.get("provenance_source", "external")),
            provenance_confidence=str(args.get("provenance_confidence", "unknown")),
            content=str(args["content"]) if args.get("content") is not None else None,
            source=str(args.get("source", "engine")),
        )

    def _op_lock_all(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root")
        locked = self.manager.lock_all(args["project_root"], source=str(args.get("source", "unknown")))
        return {"locked": locked}

    def _op_read_content(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root", "path")
        return self.manager.read_content(
            args["project_root"],
            args["path"],
            password=str(args["password"]) if args.get("password") else None,
            source=str(args.get("source", "unknown")),
        )

    def _op_security_check(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root")
        return self.manager.security_check(args["project_root"])

    def _op_list_password_groups(self, args: dict[str, Any]) -> dict[str, object]:
        self._require(args, "project_root")
        return {"groups": self.manager.list_password_groups(args["project_root"])}
