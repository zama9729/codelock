"""Provenance models for edit attribution."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class EditSource(str, Enum):
    """Strongest available source signal — never guess AI."""

    HUMAN = "human"
    AI = "ai"
    TERMINAL = "terminal"
    GIT = "git"
    EXTERNAL = "external"
    UNKNOWN = "unknown"

    @classmethod
    def parse(cls, value: str | None) -> EditSource:
        text = str(value or "unknown").strip().lower()
        aliases = {
            "ide": "human",
            "user": "human",
            "agent": "ai",
            "copilot": "ai",
            "cursor": "ai",
            "cli": "terminal",
            "shell": "terminal",
        }
        text = aliases.get(text, text)
        try:
            return cls(text)
        except ValueError:
            return cls.UNKNOWN


class Confidence(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"

    @classmethod
    def parse(cls, value: str | None) -> Confidence:
        text = str(value or "unknown").strip().lower()
        try:
            return cls(text)
        except ValueError:
            return cls.UNKNOWN


@dataclass(frozen=True)
class ProvenanceContext:
    source: EditSource = EditSource.UNKNOWN
    confidence: Confidence = Confidence.UNKNOWN
    session_id: str = ""
    adapter: str = ""

    def as_dict(self) -> dict[str, str]:
        payload = {
            "provenance_source": self.source.value,
            "provenance_confidence": self.confidence.value,
        }
        if self.session_id:
            payload["provenance_session"] = self.session_id
        if self.adapter:
            payload["provenance_adapter"] = self.adapter
        return payload

    @classmethod
    def from_params(
        cls,
        *,
        provenance_source: str | None = None,
        provenance_confidence: str | None = None,
        provenance_session: str | None = None,
        provenance_adapter: str | None = None,
        source: str | None = None,
    ) -> ProvenanceContext:
        """Build from IPC/evaluation parameters."""
        resolved = provenance_source or source
        src = EditSource.parse(resolved)
        conf = Confidence.parse(provenance_confidence)
        if conf is Confidence.UNKNOWN and src is not EditSource.UNKNOWN:
            if src in {EditSource.HUMAN, EditSource.GIT}:
                conf = Confidence.HIGH
            elif src is EditSource.AI:
                conf = Confidence.MEDIUM
            elif src in {EditSource.TERMINAL, EditSource.EXTERNAL}:
                conf = Confidence.LOW
        return cls(
            source=src,
            confidence=conf,
            session_id=str(provenance_session or "").strip(),
            adapter=str(provenance_adapter or "").strip(),
        )
