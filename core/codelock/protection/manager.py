"""Protection manager — single source of truth for decisions."""

from __future__ import annotations

import threading
from dataclasses import dataclass, replace
from pathlib import Path
import uuid

from codelock import __version__
from codelock.audit.logger import AuditLogger
from codelock.audit.models import AuditEvent
from codelock.constants import ALL_ACTIONS, FILE_OPERATIONS, PROTECTED_ACTIONS, SOURCES
from codelock.exceptions import (
    AuthenticationError,
    AuthorizationError,
    CodeLockError,
    PathSecurityError,
    PolicyError,
    PolicyIntegrityError,
    SecretStoreError,
)
from codelock.logging_config import get_logger
from codelock.policy.evaluator import EvaluationResult, evaluate_rules
from codelock.policy.models import Decision, Policy, ProtectionMode, ProtectionRule
from codelock.policy.parser import PolicyParser, ValidationResult
from codelock.protection.content_keys import ContentKeyCache
from codelock.protection.denylist import is_protection_denied, protection_denied_reason
from codelock.protection.persistent_sessions import PersistentSessionStore
from codelock.protection.resource_meta import ResourceMetadataStore
from codelock.protection.rules import (
    compute_specificity,
    invalidate_rule_cache,
    normalize_action,
    select_effective_rule,
)
from codelock.protection.sessions import SessionStore, UnlockDuration
from codelock.provenance.models import EditSource, ProvenanceContext
from codelock.security.authorization import AuthorizationService
from codelock.security.integrity import PolicyIntegrityService
from codelock.security.password import PasswordService
from codelock.security.recovery import RecoveryService
from codelock.security.secrets import SecretStore
from codelock.security.vault import PasswordVault
from codelock.storage.content_vault import ContentVault, is_stub_file
from codelock.storage.paths import (
    AppPaths,
    normalize_policy_pattern,
    project_relative_path,
    resolve_project_root,
)
from codelock.storage.repository import StorageRepository

_log = get_logger()


@dataclass
class ProjectStatus:
    project_id: str
    root_path: str
    rule_count: int
    protected_count: int
    warn_count: int
    block_count: int
    allow_count: int
    password_count: int
    unlocked: bool
    unlock: dict[str, object] | None
    has_password: bool
    policy_path: str
    rules: list[dict[str, object]]
    policy_name: str = "CodeLock"
    policy_enabled: bool = True

    def as_dict(self) -> dict[str, object]:
        return {
            "project_id": self.project_id,
            "root_path": self.root_path,
            "rule_count": self.rule_count,
            "protected_count": self.protected_count,
            "warn_count": self.warn_count,
            "block_count": self.block_count,
            "allow_count": self.allow_count,
            "password_count": self.password_count,
            "unlocked": self.unlocked,
            "unlock": self.unlock,
            "has_password": self.has_password,
            "policy_path": self.policy_path,
            "rules": self.rules,
            "policy_name": self.policy_name,
            "policy_enabled": self.policy_enabled,
        }


class ProtectionManager:
    """Process-local engine facade. Sessions live only in this process."""

    def __init__(self, paths: AppPaths | None = None) -> None:
        self._paths = paths or AppPaths.default()
        self._paths.ensure_layout()
        self._repo = StorageRepository(self._paths)
        self._parser = PolicyParser()
        self._secrets = SecretStore(self._paths)
        self._auth = AuthorizationService(self._secrets, PasswordService())
        self._passwords = PasswordService()
        self._vault = PasswordVault(self._paths, self._passwords)
        self._sessions = PersistentSessionStore(self._paths, SessionStore())
        self._recovery = RecoveryService(self._paths, self._passwords)
        self._integrity = PolicyIntegrityService(self._paths)
        self._resource_meta = ResourceMetadataStore(self._paths)
        self._audit = AuditLogger(self._paths)
        self._content_keys = ContentKeyCache()
        self._lock = threading.RLock()
        self._policy_cache: dict[str, tuple[float, int, Policy]] = {}

    def version(self) -> str:
        return __version__

    def evaluate(
        self,
        project_root: str | Path,
        path: str | Path,
        operation: str = "MODIFY",
        source: str = "unknown",
        *,
        confirmed: bool = False,
        simulate: bool = False,
        provenance_source: str | None = None,
        provenance_confidence: str | None = None,
        provenance_session: str | None = None,
        provenance_adapter: str | None = None,
    ) -> EvaluationResult:
        op = _normalize_file_operation(operation)
        src = _normalize_source(source)
        provenance = ProvenanceContext.from_params(
            provenance_source=provenance_source,
            provenance_confidence=provenance_confidence,
            provenance_session=provenance_session,
            provenance_adapter=provenance_adapter,
            source=source,
        )
        with self._lock:
            root, project_id = self._bind_project(project_root)
            if op is None:
                result = EvaluationResult(
                    decision=Decision.FAIL_CLOSED,
                    mode=ProtectionMode.BLOCK,
                    matched_rule=None,
                    path=str(path),
                    relative_path=str(path),
                    reason="Unknown or unsupported action. CodeLock did not authorize this operation.",
                    fail_closed=True,
                    action=str(operation or ""),
                )
                if not simulate:
                    self._audit_eval(project_id, str(path), "UNKNOWN", src, result)
                return result
            try:
                relative = project_relative_path(root, path)
            except PathSecurityError as exc:
                result = EvaluationResult(
                    decision=Decision.FAIL_CLOSED,
                    mode=ProtectionMode.BLOCK,
                    matched_rule=None,
                    path=str(path),
                    relative_path=str(path),
                    reason=exc.user_message,
                    fail_closed=True,
                )
                if not simulate:
                    self._audit_eval(project_id, str(path), op, src, result)
                return result
            try:
                policy = self._load_policy(root, project_id)
            except PolicyIntegrityError:
                raise
            except PolicyError as exc:
                result = EvaluationResult(
                    decision=Decision.FAIL_CLOSED,
                    mode=ProtectionMode.BLOCK,
                    matched_rule=None,
                    path=relative,
                    relative_path=relative,
                    reason=exc.user_message,
                    fail_closed=True,
                )
                if not simulate:
                    self._audit_eval(project_id, relative, op, src, result)
                return result

            session = self._session_for(project_id, policy, relative, op)
            result = evaluate_rules(
                policy,
                relative,
                action=op,
                has_valid_session=session is not None,
                session_kind=session.kind if session else None,
                provenance=provenance,
            )
            if result.decision is Decision.WARN and confirmed and provenance.source is not EditSource.AI:
                result = EvaluationResult(
                    decision=Decision.ALLOW,
                    mode=result.mode,
                    matched_rule=result.matched_rule,
                    path=relative,
                    relative_path=relative,
                    reason="Modification confirmed by the user.",
                    authorized=True,
                    authorization="user_confirmation",
                    policy_name=result.policy_name,
                    action=result.action,
                    candidates=result.candidates,
                )
            mutating = normalize_action(op) in {"create", "edit", "delete", "rename"}
            if (
                not simulate
                and result.authorized
                and result.mode is ProtectionMode.PASSWORD
                and mutating
                and session is not None
                and session.duration.value == "once"
            ):
                self._sessions.consume_if_once(project_id, session.scope)
            if not simulate and (mutating or result.decision is not Decision.ALLOW):
                self._audit_eval(project_id, relative, op, src, result, provenance=provenance)
            return result

    def simulate(
        self,
        project_root: str | Path,
        path: str | Path,
        action: str = "edit",
    ) -> EvaluationResult:
        """Explain a decision using the same engine path. Does not consume sessions or write audit."""
        return self.evaluate(
            project_root,
            path,
            operation=action,
            source="unknown",
            simulate=True,
        )

    def set_policy(
        self,
        project_root: str | Path,
        payload: dict[str, object],
        source: str = "unknown",
    ) -> Policy:
        """Replace the project policy after validation. Invalid payloads are not saved."""
        with self._lock:
            root, project_id = self._bind_project(project_root)
            import yaml

            text = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True)
            parsed = self._parser.parse_text(text, project_root=root)
            self._save_policy(root, project_id, parsed)
            self._invalidate_policy(project_id)
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=str(self._parser.policy_path(root)),
                    operation="VALIDATE",
                    result="UPDATED",
                    source=_normalize_source(source),
                    reason="Policy replaced from the builder.",
                )
            )
            return parsed

    def protect(
        self,
        project_root: str | Path,
        path: str | Path,
        mode: str = "password",
        source: str = "unknown",
        password: str | None = None,
        lock_id: str | None = None,
        policy_id: str | None = None,
        policy_name: str | None = None,
        description: str | None = None,
        actions: list[str] | None = None,
        group_name: str | None = None,
    ) -> ProtectionRule:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            pattern = _rule_pattern(root, path)
            try:
                probe = project_relative_path(root, path)
            except PathSecurityError:
                probe = pattern.replace("/**", "").replace("*", "")
            if is_protection_denied(probe) or (
                not any(ch in pattern for ch in "*?[") and is_protection_denied(pattern)
            ):
                raise AuthorizationError(protection_denied_reason(probe))
            protection_mode = ProtectionMode.parse(mode)
            assigned = ""
            if protection_mode is ProtectionMode.PASSWORD:
                assigned = self._bind_lock_password(project_id, password, lock_id)
            elif password:
                assigned = self._bind_lock_password(project_id, password, lock_id)
            policy = self._load_policy(root, project_id)
            policy.rules = [existing for existing in policy.rules if existing.path != pattern]
            if actions:
                parsed_actions = tuple(
                    normalize_action(item)
                    for item in actions
                    if normalize_action(item) in ALL_ACTIONS
                )
                if not parsed_actions:
                    raise AuthorizationError("At least one valid action is required.")
            else:
                parsed_actions = ALL_ACTIONS if protection_mode is ProtectionMode.PASSWORD else PROTECTED_ACTIONS
            rule = ProtectionRule(
                path=pattern,
                mode=protection_mode,
                source_index=len(policy.rules),
                specificity=compute_specificity(pattern),
                actions=parsed_actions,
                lock_id=assigned,
                policy_id=str(policy_id or "").strip(),
                policy_name=str(group_name or policy_name or "").strip(),
                description=str(description or "").strip(),
            )
            policy.rules.append(rule)
            self._save_policy(root, project_id, policy)
            self._invalidate_policy(project_id)
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=rule.path,
                    operation="PROTECT",
                    result="APPLIED",
                    mode=rule.mode.value,
                    source=_normalize_source(source),
                    reason="Protection rule added.",
                )
            )
            if password and protection_mode is ProtectionMode.PASSWORD:
                self._vault.record(project_id, rule.path, assigned, password)
            self._maybe_encrypt_at_rest(root, rule, password, path)
            return rule

    def unprotect(
        self,
        project_root: str | Path,
        path: str | Path,
        source: str = "unknown",
        password: str | None = None,
    ) -> bool:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            key = _rule_pattern(root, path)
            policy = self._load_policy(root, project_id)
            dropped = [rule for rule in policy.rules if rule.path == key]
            for rule in dropped:
                self._authorize_removal(project_id, rule, password, policy)
            remaining = [rule for rule in policy.rules if rule.path != key]
            removed = len(remaining) != len(policy.rules)
            policy.rules = remaining
            self._save_policy(root, project_id, policy)
            self._invalidate_policy(project_id)
            for rule in dropped:
                self._drop_unused_lock(project_id, rule.lock_id, remaining)
                self._vault.remove_path(project_id, rule.path)
                self._maybe_restore_at_rest(root, key, password, path)
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=key,
                    operation="UNPROTECT",
                    result="REMOVED" if removed else "NOOP",
                    source=_normalize_source(source),
                    reason="Protection rule removed." if removed else "No matching rule.",
                )
            )
            return removed

    def change_protection(
        self,
        project_root: str | Path,
        path: str | Path,
        mode: str,
        source: str = "unknown",
        password: str | None = None,
    ) -> ProtectionRule:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            key = _rule_pattern(root, path)
            policy = self._load_policy(root, project_id)
            existing = next((rule for rule in policy.rules if rule.path == key), None)
            if existing is not None and existing.mode is not ProtectionMode.ALLOW:
                self._authorize_removal(project_id, existing, password, policy)
        return self.protect(
            project_root,
            path,
            mode=mode,
            source=source,
            password=password,
        )

    def set_password(self, project_root: str | Path, password: str, source: str = "unknown") -> None:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            self._auth.set_password(project_id, password)
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=".",
                    operation="SET_PASSWORD",
                    result="UPDATED",
                    source=_normalize_source(source),
                    reason="Project password created or rotated.",
                )
            )
            _log.info("project password updated", extra={"data": {"project_id": project_id}})

    def verify_password(self, project_root: str | Path, password: str) -> bool:
        with self._lock:
            _, project_id = self._bind_project(project_root)
            try:
                return self._auth.verify_password(project_id, password)
            except SecretStoreError as exc:
                raise AuthenticationError(exc.user_message, technical_detail=exc.technical_detail) from exc

    def unlock(
        self,
        project_root: str | Path,
        password: str,
        duration: str = "15m",
        source: str = "unknown",
        path: str | Path | None = None,
    ) -> dict[str, object]:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            parsed = UnlockDuration.parse(duration)
            scope = ""
            audit_path = "."
            if path not in (None, ""):
                relative = project_relative_path(root, path)
                policy = self._load_policy(root, project_id)
                rule = select_effective_rule(policy.rules, relative, "edit")
                if rule is None or rule.mode is not ProtectionMode.PASSWORD:
                    raise AuthorizationError("This file is not password-locked.")
                scope = rule.lock_id
                audit_path = relative
            try:
                ok = self._auth.verify_password(project_id, password, lock_id=scope)
            except SecretStoreError as exc:
                raise AuthenticationError(exc.user_message, technical_detail=exc.technical_detail) from exc
            if not ok:
                self._audit.record(
                    AuditEvent.create(
                        project_id=project_id,
                        path=audit_path,
                        operation="UNLOCK",
                        result="BLOCKED",
                        source=_normalize_source(source),
                        reason="Authorization required",
                    )
                )
                raise AuthenticationError("Incorrect password.")
            session = self._sessions.create(project_id, parsed, scope=scope)
            vault = ContentVault(root)
            self._content_keys.cache_unlock(project_id, scope, password, vault)
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=audit_path,
                    operation="UNLOCK",
                    result="AUTHORIZED",
                    authorization=session.kind,
                    source=_normalize_source(source),
                    reason=f"Unlocked ({session.duration.value}).",
                )
            )
            return session.as_dict()

    def lock(
        self,
        project_root: str | Path,
        source: str = "unknown",
        path: str | Path | None = None,
    ) -> bool:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            scope: str | None = None
            audit_path = "."
            if path not in (None, ""):
                relative = project_relative_path(root, path)
                policy = self._load_policy(root, project_id)
                rule = select_effective_rule(policy.rules, relative, "edit")
                scope = rule.lock_id if rule else ""
                audit_path = relative
            changed = self._sessions.lock(project_id, scope)
            vault = ContentVault(root)
            if scope is None:
                self._content_keys.clear_project(project_id)
            elif scope:
                self._content_keys.clear_lock(project_id, scope, vault)
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=audit_path,
                    operation="LOCK",
                    result="LOCKED",
                    source=_normalize_source(source),
                    reason="Temporary authorization cleared.",
                )
            )
            return changed

    def status(self, project_root: str | Path) -> ProjectStatus:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            policy, _integrity_ok = self._load_policy_resilient(root, project_id)
            scopes = self._sessions.active_scopes(project_id)
            project_unlocked = "" in scopes
            counts = {mode: 0 for mode in ProtectionMode}
            serialized: list[dict[str, object]] = []
            for rule in policy.rules:
                counts[rule.mode] += 1
                item = rule.as_dict()
                item["unlocked"] = project_unlocked or bool(rule.lock_id and rule.lock_id in scopes)
                serialized.append(item)
            protected = sum(
                1 for rule in policy.rules if rule.mode is not ProtectionMode.ALLOW
            )
            session = self._sessions.get_active(project_id)
            return ProjectStatus(
                project_id=project_id,
                root_path=str(root),
                rule_count=len(policy.rules),
                protected_count=protected,
                warn_count=counts[ProtectionMode.WARN],
                block_count=counts[ProtectionMode.BLOCK],
                allow_count=counts[ProtectionMode.ALLOW],
                password_count=counts[ProtectionMode.PASSWORD],
                unlocked=bool(scopes),
                unlock=session.as_dict() if session else None,
                has_password=self._auth.has_password(project_id),
                policy_path=str(self._parser.policy_path(root)),
                rules=serialized,
                policy_name=policy.name,
                policy_enabled=policy.enabled,
            )

    def audit(
        self,
        project_root: str | Path,
        limit: int = 200,
        *,
        path_contains: str | None = None,
        result: str | None = None,
    ) -> list[AuditEvent]:
        with self._lock:
            _, project_id = self._bind_project(project_root)
            events = self._audit.query(project_id, limit=limit)
            if path_contains:
                needle = path_contains.lower()
                events = [event for event in events if needle in event.path.lower()]
            if result:
                wanted = result.lower()
                events = [event for event in events if (event.result or "").lower() == wanted]
            return events

    def resource_state(self, project_root: str | Path, path: str | Path) -> dict[str, object]:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            relative = project_relative_path(root, path)
            policy = self._load_policy(root, project_id)
            rule = select_effective_rule(policy.rules, relative, "edit")
            scopes = self._sessions.active_scopes(project_id)
            if rule is None or rule.mode is ProtectionMode.ALLOW:
                return {
                    "protected": False,
                    "relative_path": relative,
                    "mode": "allow",
                    "unlocked": False,
                    "policy_id": "",
                    "policy_name": "",
                }
            unlocked = bool(rule.lock_id and rule.lock_id in scopes)
            has_local_password = False
            if rule.mode is ProtectionMode.PASSWORD:
                if rule.lock_id:
                    has_local_password = self._auth.has_password(project_id, lock_id=rule.lock_id)
                else:
                    has_local_password = self._auth.has_password(project_id)
            vault = ContentVault(root)
            encrypted_at_rest = vault.is_encrypted(relative)
            return {
                "protected": True,
                "relative_path": relative,
                "mode": rule.mode.value,
                "unlocked": unlocked,
                "policy_id": rule.policy_id,
                "policy_name": rule.policy_name or rule.reason,
                "description": rule.description,
                "path": rule.path,
                "has_local_password": has_local_password,
                "encrypted_at_rest": encrypted_at_rest,
                "actions": list(rule.actions),
            }

    def list_policies(self, project_root: str | Path) -> list[dict[str, object]]:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            policy, _integrity_ok = self._load_policy_resilient(root, project_id)
            groups: dict[str, dict[str, object]] = {}
            for rule in policy.rules:
                if rule.mode is ProtectionMode.ALLOW:
                    continue
                key = _policy_group_key(rule)
                entry = groups.get(key)
                if entry is None:
                    entry = {
                        "policy_id": key,
                        "policy_name": rule.policy_name or _humanize_path(rule.path),
                        "description": rule.description or _default_description(rule.mode),
                        "mode": rule.mode.value,
                        "actions": list(rule.actions),
                        "resources": [],
                        "lock_id": rule.lock_id,
                        "synthetic": not bool(rule.policy_id),
                    }
                    groups[key] = entry
                resources = entry["resources"]
                assert isinstance(resources, list)
                for pattern in rule.resources:
                    if pattern not in resources:
                        resources.append(pattern)
            return list(groups.values())

    def delete_policy(self, project_root: str | Path, policy_id: str, source: str = "unknown") -> int:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            policy, _integrity_ok = self._load_policy_resilient(root, project_id)
            wanted = str(policy_id or "").strip()
            if not wanted:
                return 0
            dropped: list[ProtectionRule] = []
            remaining: list[ProtectionRule] = []
            for rule in policy.rules:
                if _policy_group_key(rule) == wanted:
                    dropped.append(rule)
                    continue
                remaining.append(rule)
            if not dropped:
                return 0
            policy.rules = remaining
            self._save_policy(root, project_id, policy)
            self._invalidate_policy(project_id)
            for rule in dropped:
                self._drop_unused_lock(project_id, rule.lock_id, remaining)
                self._vault.remove_path(project_id, rule.path)
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=".",
                    operation="UNPROTECT",
                    result="REMOVED",
                    source=_normalize_source(source),
                    reason=f"Policy {wanted} deleted.",
                )
            )
            return len(dropped)

    def update_policy(
        self,
        project_root: str | Path,
        policy_id: str,
        *,
        policy_name: str | None = None,
        description: str | None = None,
        source: str = "unknown",
    ) -> int:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            policy, _integrity_ok = self._load_policy_resilient(root, project_id)
            wanted = str(policy_id or "").strip()
            if not wanted:
                return 0
            updated = 0
            new_rules: list[ProtectionRule] = []
            for rule in policy.rules:
                if _policy_group_key(rule) != wanted:
                    new_rules.append(rule)
                    continue
                updates: dict[str, str] = {}
                if policy_name is not None and policy_name.strip():
                    updates["policy_name"] = policy_name.strip()
                if description is not None:
                    updates["description"] = description.strip()
                if updates:
                    new_rules.append(replace(rule, **updates))
                    updated += 1
                else:
                    new_rules.append(rule)
            if not updated:
                return 0
            policy.rules = new_rules
            self._save_policy(root, project_id, policy)
            self._invalidate_policy(project_id)
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=".",
                    operation="PROTECT",
                    result="UPDATED",
                    source=_normalize_source(source),
                    reason=f"Policy {wanted} metadata updated.",
                )
            )
            return updated

    def vault_setup(self, project_root: str | Path, backup_password: str, source: str = "unknown") -> dict[str, object]:
        with self._lock:
            _, project_id = self._bind_project(project_root)
            self._vault.set_backup_password(project_id, backup_password)
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=".",
                    operation="SET_PASSWORD",
                    result="UPDATED",
                    source=_normalize_source(source),
                    reason="Encrypted password backup configured.",
                )
            )
            return {"configured": True}

    def vault_status(self, project_root: str | Path) -> dict[str, object]:
        with self._lock:
            _, project_id = self._bind_project(project_root)
            return {
                "configured": self._vault.has_backup(project_id),
                "session_active": self._vault.session_active(project_id),
            }

    def vault_unlock(self, project_root: str | Path, backup_password: str) -> dict[str, object]:
        with self._lock:
            _, project_id = self._bind_project(project_root)
            self._vault.unlock(project_id, backup_password)
            return {"ok": True}

    def vault_export(self, project_root: str | Path, backup_password: str) -> dict[str, str]:
        with self._lock:
            _, project_id = self._bind_project(project_root)
            return self._vault.export_blob(project_id, backup_password)

    def vault_view(self, project_root: str | Path, backup_password: str) -> list[dict[str, str]]:
        with self._lock:
            _, project_id = self._bind_project(project_root)
            return self._vault.view_entries(project_id, backup_password)

    def clear_password(self, project_root: str | Path, source: str = "unknown") -> bool:
        """Delete the stored password hash. Never writes the secret itself."""
        with self._lock:
            root, project_id = self._bind_project(project_root)
            existed = self._auth.has_password(project_id)
            self._sessions.lock(project_id)
            self._auth.delete_all(project_id)
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=".",
                    operation="SET_PASSWORD",
                    result="REMOVED",
                    source=_normalize_source(source),
                    reason="Local password hash removed.",
                )
            )
            return existed

    def reset(
        self,
        project_root: str | Path,
        source: str = "unknown",
        password: str | None = None,
    ) -> dict[str, object]:
        """Remove local password and all protection rules. Policy file is emptied, not deleted."""
        with self._lock:
            root, project_id = self._bind_project(project_root)
            policy = self._load_policy(root, project_id)
            self._verify_reset_password(project_id, policy, password)
            self.clear_password(root, source=source)
            policy = Policy(version=1, rules=[], project_root=root, source_path=self._parser.policy_path(root))
            self._save_policy(root, project_id, policy)
            self._invalidate_policy(project_id)
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=".",
                    operation="UNPROTECT",
                    result="RESET",
                    source=_normalize_source(source),
                    reason="CodeLock reset: rules and password removed.",
                )
            )
            return {"ok": True, "project_id": project_id}

    def validate_policy(self, project_root: str | Path) -> ValidationResult:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            path = self._parser.policy_path(root)
            if not path.exists():
                result = ValidationResult(ok=True, issues=[], policy=Policy(version=1, rules=[]))
            else:
                result = self._parser.validate_text(path.read_text(encoding="utf-8"))
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=str(path),
                    operation="VALIDATE",
                    result="OK" if result.ok else "INVALID",
                    reason="Policy is valid." if result.ok else "Policy validation failed.",
                )
            )
            return result

    def _bind_project(self, project_root: str | Path) -> tuple[Path, str]:
        root = resolve_project_root(project_root)
        meta = self._repo.register_project(root)
        return root, meta.project_id

    def _session_for(self, project_id: str, policy: Policy, relative: str, operation: str):
        wanted = normalize_action(operation)
        rule = select_effective_rule(policy.rules, relative, wanted)
        scope = rule.lock_id if rule else ""
        session = self._sessions.get_active(project_id, scope)
        return session

    def _authorize_removal(
        self,
        project_id: str,
        rule: ProtectionRule,
        password: str | None,
        policy: Policy,
    ) -> None:
        if rule.mode is ProtectionMode.ALLOW:
            return
        if not password:
            raise AuthorizationError("Password required to remove or change this protection.")
        if rule.lock_id:
            if self._auth.has_password(project_id, lock_id=rule.lock_id):
                if not password:
                    raise AuthorizationError("Password required to remove or change this protection.")
                if not self._auth.verify_password(project_id, password, lock_id=rule.lock_id):
                    raise AuthenticationError("Incorrect password.")
            return
        if rule.mode is ProtectionMode.PASSWORD and self._auth.has_password(project_id):
            if not password:
                raise AuthorizationError("Password required to remove or change this protection.")
            if self._auth.verify_password(project_id, password):
                return
            raise AuthenticationError("Incorrect password.")
        lock_ids = {item.lock_id for item in policy.rules if item.lock_id}
        if lock_ids:
            known = [item for item in lock_ids if self._auth.has_password(project_id, lock_id=item)]
            if known:
                if not password:
                    raise AuthorizationError("Password required to remove or change this protection.")
                if any(self._auth.verify_password(project_id, password, lock_id=item) for item in known):
                    return
                raise AuthenticationError("Incorrect password.")
            return
        if self._auth.has_password(project_id):
            if not password:
                raise AuthorizationError("Password required to remove or change this protection.")
            if self._auth.verify_password(project_id, password):
                return
            raise AuthenticationError("Incorrect password.")
        return

    def _verify_reset_password(self, project_id: str, policy: Policy, password: str | None) -> None:
        protected = [rule for rule in policy.rules if rule.mode is not ProtectionMode.ALLOW]
        if not protected and not self._auth.has_password(project_id):
            return
        if not password:
            raise AuthorizationError("Password required to remove all locks.")
        lock_ids = {rule.lock_id for rule in policy.rules if rule.lock_id}
        if lock_ids:
            for lock_id in lock_ids:
                if not self._auth.verify_password(project_id, password, lock_id=lock_id):
                    raise AuthenticationError(
                        "Incorrect password. If locks use different passwords, remove each lock individually."
                    )
            return
        if self._auth.has_password(project_id):
            if not self._auth.verify_password(project_id, password):
                raise AuthenticationError("Incorrect password.")
            return
        if protected:
            raise AuthorizationError(
                "Set a password on at least one lock before resetting, or remove rules individually."
            )

    def _bind_lock_password(self, project_id: str, password: str | None, lock_id: str | None) -> str:
        if password:
            assigned = str(lock_id or uuid.uuid4().hex[:16]).strip().lower()
            if self._auth.has_password(project_id, assigned):
                if not self._auth.verify_password(project_id, password, lock_id=assigned):
                    raise AuthenticationError("Incorrect password for this lock.")
            else:
                self._auth.set_password(project_id, password, lock_id=assigned)
            return assigned
        if not self._auth.has_password(project_id):
            raise AuthorizationError("Set a password for this file or folder before locking.")
        return str(lock_id or "").strip().lower()

    def _drop_unused_lock(self, project_id: str, lock_id: str, remaining: list[ProtectionRule]) -> None:
        if not lock_id:
            return
        if any(rule.lock_id == lock_id for rule in remaining):
            return
        self._sessions.lock(project_id, lock_id)
        self._auth.delete_password(project_id, lock_id)

    def _load_policy(self, root: Path, project_id: str, *, verify_integrity: bool = True) -> Policy:
        path = self._parser.policy_path(root)
        if not path.exists():
            return Policy(version=1, rules=[], project_root=root, source_path=path)
        try:
            raw = path.read_bytes()
        except OSError as exc:
            raise PolicyError(
                "Unable to read the project policy file.",
                technical_detail=str(exc),
            ) from exc
        if verify_integrity and self._integrity.has_signature(project_id):
            self._integrity.require_valid(project_id, raw)
        elif not self._integrity.has_signature(project_id):
            self._integrity.sign(project_id, raw)
        stat = path.stat()
        cached = self._policy_cache.get(project_id)
        if cached and cached[0] == stat.st_mtime and cached[1] == stat.st_size:
            return cached[2]
        policy = self._parser.parse_file(path, project_root=root)
        self._policy_cache[project_id] = (stat.st_mtime, stat.st_size, policy)
        return policy

    def _load_policy_resilient(self, root: Path, project_id: str) -> tuple[Policy, bool]:
        try:
            return self._load_policy(root, project_id, verify_integrity=True), True
        except PolicyIntegrityError:
            return self._load_policy(root, project_id, verify_integrity=False), False

    def _save_policy(self, root: Path, project_id: str, policy: Policy) -> Path:
        saved = self._parser.save(root, policy)
        raw = saved.read_bytes()
        self._integrity.sign(project_id, raw)
        self._invalidate_policy(project_id)
        return saved

    def _invalidate_policy(self, project_id: str) -> None:
        self._policy_cache.pop(project_id, None)
        invalidate_rule_cache()

    def _audit_eval(
        self,
        project_id: str,
        path: str,
        operation: str,
        source: str,
        result: EvaluationResult,
        *,
        provenance: ProvenanceContext | None = None,
    ) -> None:
        result_name = {
            Decision.ALLOW: "AUTHORIZED" if result.authorized else "ALLOWED",
            Decision.WARN: "WARNED",
            Decision.REQUIRE_PASSWORD: "BLOCKED",
            Decision.BLOCK: "BLOCKED",
            Decision.FAIL_CLOSED: "BLOCKED",
        }[result.decision]
        self._audit.record(
            AuditEvent.create(
                project_id=project_id,
                path=path,
                operation=operation,
                result=result_name,
                mode=result.mode.value if result.matched_rule or result.fail_closed else None,
                authorization=result.authorization,
                source=source,
                reason=result.reason,
                provenance_source=provenance.source.value if provenance else None,
                provenance_confidence=provenance.confidence.value if provenance else None,
            )
        )

    def security_status(self, project_root: str | Path) -> dict[str, object]:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            policy_path = self._parser.policy_path(root)
            integrity_ok = True
            if policy_path.is_file():
                try:
                    self._integrity.require_valid(project_id, policy_path.read_bytes())
                except PolicyIntegrityError:
                    integrity_ok = False
            if not integrity_ok and policy_path.is_file():
                raw = policy_path.read_bytes()
                policy_peek, _ = self._load_policy_resilient(root, project_id)
                if not policy_peek.rules:
                    self._integrity.restore_trusted(project_id, raw)
                    integrity_ok = True
            scopes = self._sessions.active_scopes(project_id)
            policy, _integrity_ok = (
                self._load_policy_resilient(root, project_id)
                if not integrity_ok
                else (self._load_policy(root, project_id), True)
            )
            return {
                "recovery_configured": self._recovery.is_configured(project_id),
                "policy_integrity_verified": integrity_ok,
                "policy_signed": self._integrity.has_signature(project_id),
                "authorization_active": bool(scopes),
                "active_scopes": sorted(scopes),
                "offline_mode": True,
                "password_protection_active": any(
                    rule.mode is ProtectionMode.PASSWORD for rule in policy.rules
                ),
            }

    def recovery_generate(self) -> str:
        return RecoveryService.generate_key()

    def recovery_setup(self, project_root: str | Path, recovery_key: str, source: str = "unknown") -> dict[str, object]:
        with self._lock:
            _, project_id = self._bind_project(project_root)
            self._recovery.setup(project_id, recovery_key)
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=".",
                    operation="RECOVERY",
                    result="CONFIGURED",
                    source=_normalize_source(source),
                    reason="Recovery key configured.",
                )
            )
            return {"configured": True}

    def recovery_status(self, project_root: str | Path) -> dict[str, object]:
        with self._lock:
            _, project_id = self._bind_project(project_root)
            return {"configured": self._recovery.is_configured(project_id)}

    def recovery_reset_passwords(
        self,
        project_root: str | Path,
        recovery_key: str,
        new_password: str,
        source: str = "unknown",
    ) -> dict[str, object]:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            if not self._recovery.verify(project_id, recovery_key):
                raise AuthenticationError("Invalid recovery key.")
            self._auth.set_password(project_id, new_password)
            policy = self._load_policy(root, project_id)
            updated = 0
            for rule in policy.rules:
                if rule.mode is ProtectionMode.PASSWORD and rule.lock_id:
                    self._auth.set_password(project_id, new_password, lock_id=rule.lock_id)
                    updated += 1
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=".",
                    operation="RECOVERY",
                    result="PASSWORD_RESET",
                    source=_normalize_source(source),
                    reason="Passwords reset using recovery key.",
                )
            )
            return {"updated_locks": updated, "project_password": True}

    def change_password(
        self,
        project_root: str | Path,
        current_password: str,
        new_password: str,
        source: str = "unknown",
    ) -> dict[str, object]:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            if not self._auth.verify_password(project_id, current_password):
                raise AuthenticationError("Current password is incorrect.")
            self._auth.set_password(project_id, new_password)
            policy = self._load_policy(root, project_id)
            updated = 0
            for rule in policy.rules:
                if rule.mode is ProtectionMode.PASSWORD and rule.lock_id:
                    if self._auth.verify_password(project_id, current_password, lock_id=rule.lock_id):
                        self._auth.set_password(project_id, new_password, lock_id=rule.lock_id)
                        updated += 1
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=".",
                    operation="SET_PASSWORD",
                    result="UPDATED",
                    source=_normalize_source(source),
                    reason="Password changed.",
                )
            )
            return {"updated_locks": updated}

    def restore_policy_integrity(self, project_root: str | Path, source: str = "unknown") -> dict[str, object]:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            path = self._parser.policy_path(root)
            if not path.is_file():
                raise PolicyError("No policy file exists to restore.")
            raw = path.read_bytes()
            digest = self._integrity.restore_trusted(project_id, raw)
            self._invalidate_policy(project_id)
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=".",
                    operation="VALIDATE",
                    result="RESTORED",
                    source=_normalize_source(source),
                    reason="Policy integrity signature restored.",
                )
            )
            return {"digest": digest}

    def reconcile_external_change(
        self,
        project_root: str | Path,
        path: str | Path,
        *,
        operation: str = "EDIT",
        provenance_source: str = "external",
        provenance_confidence: str = "unknown",
        content: str | None = None,
        source: str = "engine",
    ) -> dict[str, object]:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            relative = project_relative_path(root, path)
            policy = self._load_policy(root, project_id)
            rule = select_effective_rule(policy.rules, relative, "edit")
            changed = False
            if content is not None:
                digest = ResourceMetadataStore.hash_text(content)
                expected = self._resource_meta.get(project_id, relative)
                changed = expected is not None and expected != digest
                self._resource_meta.set(project_id, relative, digest)
            provenance = ProvenanceContext.from_params(
                provenance_source=provenance_source,
                provenance_confidence=provenance_confidence,
            )
            session = self._session_for(project_id, policy, relative, "edit")
            result = evaluate_rules(
                policy,
                relative,
                action="edit",
                has_valid_session=session is not None,
                provenance=provenance,
            )
            self._audit.record(
                AuditEvent.create(
                    project_id=project_id,
                    path=relative,
                    operation=operation,
                    result="DETECTED" if changed else "OBSERVED",
                    mode=result.mode.value if rule else None,
                    source=_normalize_source(source),
                    reason="External change detected." if changed else "External change observed.",
                    provenance_source=provenance.source.value,
                    provenance_confidence=provenance.confidence.value,
                )
            )
            return {
                "changed": changed,
                "decision": result.decision.value,
                "provenance_source": provenance.source.value,
            }

    def list_password_groups(self, project_root: str | Path) -> list[dict[str, object]]:
        with self._lock:
            root, _project_id = self._bind_project(project_root)
            policy = self._load_policy(root, _project_id)
            groups: dict[str, dict[str, object]] = {}
            for rule in policy.rules:
                if rule.mode is not ProtectionMode.PASSWORD or not rule.lock_id:
                    continue
                entry = groups.setdefault(
                    rule.lock_id,
                    {
                        "lock_id": rule.lock_id,
                        "name": rule.policy_name or f"Group {rule.lock_id[:8]}",
                        "resources": [],
                    },
                )
                if rule.policy_name and not entry.get("name"):
                    entry["name"] = rule.policy_name
                resources = entry["resources"]
                if isinstance(resources, list):
                    resources.append(rule.path)
            return list(groups.values())

    def lock_all(self, project_root: str | Path, source: str = "unknown") -> bool:
        return self.lock(project_root, source=source, path=None)

    def read_content(
        self,
        project_root: str | Path,
        path: str | Path,
        *,
        password: str | None = None,
        source: str = "cli",
    ) -> dict[str, object]:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            relative = project_relative_path(root, path)
            policy = self._load_policy(root, project_id)
            rule = select_effective_rule(policy.rules, relative, "read")
            vault = ContentVault(root)
            if vault.is_encrypted(relative):
                rule = select_effective_rule(policy.rules, relative, "read")
                session = self._session_for(project_id, policy, relative, "read")
                cached = self._content_keys.get(project_id, relative)
                if cached is not None and session is not None:
                    content = vault.decrypt_resource_with_key(relative, key=cached)
                    return {
                        "relative_path": relative,
                        "encrypted": True,
                        "content": content.decode("utf-8", errors="replace"),
                        "size": len(content),
                    }
                if not password:
                    raise AuthorizationError("Password required to read this protected resource.")
                if rule is None or rule.mode is not ProtectionMode.PASSWORD:
                    raise AuthorizationError("Encrypted resource is not readable with the current policy.")
                if not self._auth.verify_password(project_id, password, lock_id=rule.lock_id):
                    raise AuthenticationError("Incorrect password.")
                content = vault.decrypt_resource(relative, password=password)
                if session is not None and rule.lock_id:
                    self._content_keys.cache_unlock(project_id, rule.lock_id, password, vault)
                return {
                    "relative_path": relative,
                    "encrypted": True,
                    "content": content.decode("utf-8", errors="replace"),
                    "size": len(content),
                }
            session = self._session_for(project_id, policy, relative, "read")
            result = evaluate_rules(
                policy,
                relative,
                action="read",
                has_valid_session=session is not None,
                session_kind=session.kind if session else None,
            )
            if result.decision not in {Decision.ALLOW} and not (
                result.decision is Decision.REQUIRE_PASSWORD and password
            ):
                if result.decision is Decision.REQUIRE_PASSWORD:
                    raise AuthorizationError("Password required to read this protected resource.")
                raise AuthorizationError(result.reason or "Read access denied.")
            if result.decision is Decision.REQUIRE_PASSWORD:
                if not password or not rule or not self._auth.verify_password(
                    project_id, password, lock_id=rule.lock_id
                ):
                    raise AuthenticationError("Incorrect password.")
            target = (root / relative).resolve()
            if not target.is_file():
                raise CodeLockError("Resource is not a readable file.")
            if is_stub_file(target):
                raise AuthorizationError("File content is encrypted. Authenticate with CodeLock to read it.")
            raw = target.read_bytes()
            return {
                "relative_path": relative,
                "encrypted": False,
                "content": raw.decode("utf-8", errors="replace"),
                "size": len(raw),
            }

    def security_check(self, project_root: str | Path) -> dict[str, object]:
        with self._lock:
            root, project_id = self._bind_project(project_root)
            policy = self._load_policy(root, project_id)
            vault = ContentVault(root)
            encrypted = vault.list_encrypted()
            checks: list[dict[str, object]] = [
                {
                    "name": "passwords_not_in_policy",
                    "ok": True,
                    "detail": "Policy file contains no password material.",
                },
                {
                    "name": "encrypted_at_rest",
                    "ok": len(encrypted) > 0,
                    "detail": f"{len(encrypted)} resource(s) encrypted in vault.",
                },
                {
                    "name": "ide_enforcement",
                    "ok": True,
                    "detail": "VS Code/Cursor extension enforces save/edit/rename/delete in the IDE.",
                },
                {
                    "name": "cli_read_enforcement",
                    "ok": True,
                    "detail": "Use `codelock read` for CLI access to encrypted resources.",
                },
                {
                    "name": "powershell_limitation",
                    "ok": False,
                    "detail": "Direct PowerShell Get-Content cannot be intercepted by a VS Code extension. Encrypted-at-rest mode prevents plaintext reads when active.",
                },
            ]
            return {
                "project_root": str(root),
                "checks": checks,
                "encrypted_count": len(encrypted),
                "rule_count": len(policy.rules),
            }

    def _maybe_encrypt_at_rest(
        self,
        root: Path,
        rule: ProtectionRule,
        password: str | None,
        requested: str | Path,
    ) -> None:
        if rule.mode is not ProtectionMode.PASSWORD or "read" not in rule.actions or not password:
            return
        vault = ContentVault(root)
        if any(ch in rule.path for ch in "*?["):
            folder_rel = rule.path.replace("/**", "").strip("/")
            folder = (root / folder_rel).resolve()
            if not folder.is_dir():
                return
            for file_path in folder.rglob("*"):
                if not file_path.is_file() or is_stub_file(file_path):
                    continue
                try:
                    rel = project_relative_path(root, file_path)
                except PathSecurityError:
                    continue
                if is_protection_denied(rel):
                    continue
                vault.encrypt_resource(
                    rel,
                    password=password,
                    lock_id=rule.lock_id,
                    source_file=file_path,
                )
            return
        try:
            relative = project_relative_path(root, requested)
        except PathSecurityError:
            return
        if is_protection_denied(relative):
            return
        target = (root / relative).resolve()
        if not target.is_file() or is_stub_file(target):
            return
        vault.encrypt_resource(
            relative,
            password=password,
            lock_id=rule.lock_id,
            source_file=target,
        )

    def _maybe_restore_at_rest(
        self,
        root: Path,
        pattern: str,
        password: str | None,
        requested: str | Path,
    ) -> None:
        if not password:
            return
        try:
            relative = project_relative_path(root, requested)
        except PathSecurityError:
            relative = pattern
        vault = ContentVault(root)
        if not vault.is_encrypted(relative):
            return
        target = (root / relative).resolve()
        vault.restore_plaintext(relative, password=password, target=target)


def _policy_group_key(rule: ProtectionRule) -> str:
    policy_id = str(rule.policy_id or "").strip()
    if policy_id:
        return policy_id
    return f"direct:{rule.path}:{rule.mode.value}"


def _humanize_path(pattern: str) -> str:
    text = pattern.replace("/**", "").replace("\\", "/").strip("/")
    if not text:
        return "Protection"
    parts = text.split("/")
    return parts[-1] if parts else pattern


def _default_description(mode: ProtectionMode) -> str:
    if mode is ProtectionMode.PASSWORD:
        return "Require authorization before changes."
    if mode is ProtectionMode.WARN:
        return "Ask for confirmation before allowing a change."
    if mode is ProtectionMode.BLOCK:
        return "Never allow protected changes."
    return ""


def _rule_pattern(root: Path, path: str | Path) -> str:
    requested = str(path).replace("\\", "/").strip()
    if any(char in requested for char in "*?[") or requested.endswith("/") or requested.endswith("/**"):
        return normalize_policy_pattern(requested)
    relative = project_relative_path(root, path)
    candidate = root.joinpath(*relative.split("/"))
    if candidate.is_dir():
        return normalize_policy_pattern(f"{relative}/**")
    return relative


def _normalize_file_operation(operation: str) -> str | None:
    value = str(operation or "").strip().upper()
    if not value:
        return None
    if value in {"MODIFY", "WRITE", "UPDATE"}:
        return "EDIT"
    if value in FILE_OPERATIONS and value != "MODIFY":
        return value
    return None


def _normalize_source(source: str) -> str:
    value = str(source or "unknown").strip().lower()
    if value not in SOURCES:
        return "unknown"
    return value


def describe_error(exc: BaseException) -> dict[str, str]:
    if isinstance(exc, CodeLockError):
        return exc.to_dict()
    return {
        "code": "ENGINE_ERROR",
        "message": "The protection engine encountered an unexpected error.",
        "detail": type(exc).__name__,
    }
