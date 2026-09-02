"""Policy data models. Configuration only — never passwords."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from codelock.constants import PROTECTED_ACTIONS


class ProtectionMode(str, Enum):
    ALLOW = "allow"
    WARN = "warn"
    PASSWORD = "password"
    BLOCK = "block"

    @classmethod
    def parse(cls, value: str) -> ProtectionMode:
        try:
            return cls(str(value).strip().lower())
        except ValueError as exc:
            allowed = ", ".join(m.value for m in cls)
            raise ValueError(f"Invalid protection mode {value!r}. Allowed: {allowed}") from exc


class Decision(str, Enum):
    ALLOW = "allow"
    WARN = "warn"
    REQUIRE_PASSWORD = "require_password"
    BLOCK = "block"
    FAIL_CLOSED = "fail_closed"


@dataclass(frozen=True)
class ProtectionRule:
    """A single protection rule from the project policy file."""

    path: str
    mode: ProtectionMode
    source_index: int = 0
    specificity: int = 0
    resources: tuple[str, ...] = ()
    actions: tuple[str, ...] = PROTECTED_ACTIONS
    enabled: bool = True
    reason: str = ""
    lock_id: str = ""
    policy_id: str = ""
    policy_name: str = ""
    description: str = ""
    source_modes: tuple[tuple[str, ProtectionMode], ...] = ()

    def __post_init__(self) -> None:
        if not self.resources:
            object.__setattr__(self, "resources", (self.path,))
        if not self.actions:
            object.__setattr__(self, "actions", PROTECTED_ACTIONS)

    @property
    def decision(self) -> ProtectionMode:
        return self.mode

    def mode_for_source(self, source_key: str) -> ProtectionMode:
        if self.source_modes:
            wanted = str(source_key or "unknown").strip().lower()
            for key, mode in self.source_modes:
                if key == wanted:
                    return mode
            for key, mode in self.source_modes:
                if key == "unknown":
                    return mode
        return self.mode

    def as_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "path": self.path,
            "mode": self.mode.value,
            "decision": self.mode.value,
            "resources": list(self.resources),
            "actions": list(self.actions),
            "enabled": self.enabled,
            "reason": self.reason,
            "lock_id": self.lock_id,
            "policy_id": self.policy_id,
            "policy_name": self.policy_name,
            "description": self.description,
            "source_index": self.source_index,
            "specificity": self.specificity,
        }
        if self.source_modes:
            payload["sources"] = {key: mode.value for key, mode in self.source_modes}
        return payload


@dataclass
class Policy:
    version: int
    rules: list[ProtectionRule] = field(default_factory=list)
    project_root: Path | None = None
    source_path: Path | None = None
    name: str = "CodeLock"
    enabled: bool = True

    def as_dict(self) -> dict[str, object]:
        return {
            "version": self.version,
            "name": self.name,
            "enabled": self.enabled,
            "rules": [rule.as_dict() for rule in self.rules],
        }
