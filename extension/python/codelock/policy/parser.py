"""Parse and validate human-readable YAML policy files."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import re

import yaml

from codelock.constants import (
    ALL_ACTIONS,
    CURRENT_POLICY_VERSION,
    POLICY_DIR_NAME,
    POLICY_FILENAME,
    PROTECTED_ACTIONS,
    PROVENANCE_SOURCES,
    SUPPORTED_POLICY_VERSIONS,
)
from codelock.exceptions import PolicyParseError, PolicyValidationError
from codelock.policy.models import Policy, ProtectionMode, ProtectionRule
from codelock.protection.rules import compute_specificity
from codelock.storage.paths import normalize_policy_pattern


@dataclass
class ValidationIssue:
    level: str
    message: str


@dataclass
class ValidationResult:
    ok: bool
    issues: list[ValidationIssue] = field(default_factory=list)
    policy: Policy | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "issues": [{"level": i.level, "message": i.message} for i in self.issues],
            "rule_count": len(self.policy.rules) if self.policy else 0,
            "policy": self.policy.as_dict() if self.policy else None,
        }


class PolicyParser:
    def policy_path(self, project_root: Path) -> Path:
        return Path(project_root) / POLICY_DIR_NAME / POLICY_FILENAME

    def load(self, project_root: Path) -> Policy:
        path = self.policy_path(project_root)
        if not path.exists():
            return Policy(
                version=CURRENT_POLICY_VERSION,
                rules=[],
                project_root=Path(project_root),
                source_path=path,
            )
        return self.parse_file(path, project_root=Path(project_root))

    def parse_file(self, path: Path, *, project_root: Path | None = None) -> Policy:
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise PolicyParseError(
                "Unable to read the project policy file.",
                technical_detail=str(exc),
            ) from exc
        return self.parse_text(raw, source_path=path, project_root=project_root)

    def parse_text(
        self,
        text: str,
        *,
        source_path: Path | None = None,
        project_root: Path | None = None,
    ) -> Policy:
        if not text.strip():
            raise PolicyParseError("Policy file is empty.")
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise PolicyParseError(
                "Policy file is not valid YAML.",
                technical_detail=str(exc),
            ) from exc
        if data is None:
            raise PolicyParseError("Policy file is empty.")
        if not isinstance(data, dict):
            raise PolicyParseError("Policy file must be a YAML mapping.")
        return self._from_mapping(data, source_path=source_path, project_root=project_root)

    def validate_text(self, text: str) -> ValidationResult:
        issues: list[ValidationIssue] = []
        try:
            policy = self.parse_text(text)
        except (PolicyParseError, PolicyValidationError) as exc:
            return ValidationResult(
                ok=False,
                issues=[ValidationIssue(level="error", message=exc.user_message)],
            )
        seen: dict[str, int] = {}
        for rule in policy.rules:
            if rule.path in seen:
                issues.append(
                    ValidationIssue(
                        level="warning",
                        message=(
                            f"Duplicate rule path {rule.path!r} "
                            f"(indexes {seen[rule.path]} and {rule.source_index}). "
                            "The later rule wins when specificity is equal."
                        ),
                    )
                )
            seen[rule.path] = rule.source_index
        return ValidationResult(ok=True, issues=issues, policy=policy)

    def dumps(self, policy: Policy) -> str:
        payload = {
            "version": policy.version,
            "name": policy.name,
            "enabled": policy.enabled,
            "rules": [],
        }
        for rule in policy.rules:
            item: dict[str, object] = {
                "path": rule.path,
                "mode": rule.mode.value,
                "resources": list(rule.resources),
                "actions": list(rule.actions),
                "decision": rule.mode.value,
                "enabled": rule.enabled,
            }
            if rule.reason:
                item["reason"] = rule.reason
            if rule.lock_id:
                item["lock_id"] = rule.lock_id
            if rule.policy_id:
                item["policy_id"] = rule.policy_id
            if rule.policy_name:
                item["policy_name"] = rule.policy_name
            if rule.description:
                item["description"] = rule.description
            if rule.source_modes:
                item["sources"] = {key: mode.value for key, mode in rule.source_modes}
            payload["rules"].append(item)
        return yaml.safe_dump(payload, sort_keys=False, allow_unicode=True)

    def save(self, project_root: Path, policy: Policy) -> Path:
        path = self.policy_path(project_root)
        path.parent.mkdir(parents=True, exist_ok=True)
        text = self.dumps(policy)
        tmp = path.with_suffix(".yaml.tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)
        return path

    def _from_mapping(
        self,
        data: dict[str, Any],
        *,
        source_path: Path | None,
        project_root: Path | None,
    ) -> Policy:
        if "version" not in data:
            raise PolicyValidationError("Policy is missing required field 'version'.")
        try:
            version = int(data["version"])
        except (TypeError, ValueError) as exc:
            raise PolicyValidationError("Policy version must be an integer.") from exc
        if version not in SUPPORTED_POLICY_VERSIONS:
            raise PolicyValidationError(
                f"Unsupported policy version {version}. "
                f"Supported: {sorted(SUPPORTED_POLICY_VERSIONS)}."
            )

        forbidden = {"password", "secret", "hash"}
        leaked = forbidden.intersection(k.lower() for k in data)
        if leaked:
            raise PolicyValidationError(
                "Policy file must not contain secrets.",
                technical_detail=f"Forbidden keys: {sorted(leaked)}",
            )

        raw_rules = data.get("rules", [])
        if raw_rules is None:
            raw_rules = []
        if not isinstance(raw_rules, list):
            raise PolicyValidationError("Policy 'rules' must be a list.")

        rules: list[ProtectionRule] = []
        for index, item in enumerate(raw_rules):
            rules.append(self._parse_rule(item, index))
        return Policy(
            version=version,
            rules=rules,
            project_root=project_root,
            source_path=source_path,
            name=str(data.get("name") or "CodeLock"),
            enabled=bool(data.get("enabled", True)),
        )

    def _parse_rule(self, item: Any, index: int) -> ProtectionRule:
        if not isinstance(item, dict):
            raise PolicyValidationError(f"Rule at index {index} must be a mapping.")
        resources = _parse_resources(item, index)
        path = resources[0]
        raw_mode = item.get("decision", item.get("mode"))
        if raw_mode is None:
            raise PolicyValidationError(
                f"Rule at index {index} is missing 'mode' or 'decision'."
            )
        try:
            mode = ProtectionMode.parse(str(raw_mode))
        except ValueError as exc:
            raise PolicyValidationError(
                f"Rule at index {index} has an invalid mode.",
                technical_detail=str(exc),
            ) from exc
        actions = _parse_actions(item.get("actions"), index)
        enabled = bool(item.get("enabled", True))
        reason = str(item.get("reason") or "")
        lock_id = str(item.get("lock_id") or "").strip()
        policy_id = str(item.get("policy_id") or "").strip()
        policy_name = str(item.get("policy_name") or "").strip()
        description = str(item.get("description") or "").strip()
        if lock_id and not re.fullmatch(r"[a-fA-F0-9]{8,32}", lock_id):
            raise PolicyValidationError(f"Rule at index {index} has an invalid lock_id.")
        if lock_id:
            lock_id = lock_id.lower()
        source_modes = _parse_source_modes(item.get("sources"), index)
        specificity = max(compute_specificity(pattern) for pattern in resources)
        return ProtectionRule(
            path=path,
            mode=mode,
            source_index=index,
            specificity=specificity,
            resources=tuple(resources),
            actions=tuple(actions),
            enabled=enabled,
            reason=reason,
            lock_id=lock_id,
            policy_id=policy_id,
            policy_name=policy_name,
            description=description,
            source_modes=source_modes,
        )


def _parse_source_modes(raw: Any, index: int) -> tuple[tuple[str, ProtectionMode], ...]:
    if raw is None:
        return ()
    if not isinstance(raw, dict):
        raise PolicyValidationError(f"Rule at index {index} has invalid 'sources'.")
    pairs: list[tuple[str, ProtectionMode]] = []
    for key, value in raw.items():
        source_key = str(key).strip().lower()
        if source_key not in PROVENANCE_SOURCES:
            raise PolicyValidationError(
                f"Rule at index {index} has unsupported source {key!r} in 'sources'.",
            )
        try:
            pairs.append((source_key, ProtectionMode.parse(str(value))))
        except ValueError as exc:
            raise PolicyValidationError(
                f"Rule at index {index} has invalid mode for source {key!r}.",
                technical_detail=str(exc),
            ) from exc
    return tuple(pairs)


def _parse_resources(item: dict[str, Any], index: int) -> list[str]:
    raw = item.get("resources")
    if raw is None and "path" in item:
        raw = [item["path"]]
    if not isinstance(raw, list) or not raw:
        raise PolicyValidationError(
            f"Rule at index {index} needs 'path' or a non-empty 'resources' list."
        )
    resources: list[str] = []
    for value in raw:
        try:
            resources.append(normalize_policy_pattern(str(value)))
        except Exception as exc:
            raise PolicyValidationError(
                f"Rule at index {index} has an invalid path.",
                technical_detail=str(exc),
            ) from exc
    return resources


def _parse_actions(raw: Any, index: int) -> tuple[str, ...]:
    if raw is None:
        return PROTECTED_ACTIONS
    if not isinstance(raw, list) or not raw:
        raise PolicyValidationError(f"Rule at index {index} has invalid 'actions'.")
    actions: list[str] = []
    for value in raw:
        action = str(value).strip().lower()
        if action == "modify":
            action = "edit"
        if action not in ALL_ACTIONS:
            raise PolicyValidationError(
                f"Rule at index {index} has an unsupported action {value!r}."
            )
        if action not in actions:
            actions.append(action)
    return tuple(actions)
