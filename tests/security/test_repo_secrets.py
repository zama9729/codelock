from __future__ import annotations

from pathlib import Path

FORBIDDEN = (
    "BEGIN PRIVATE KEY",
    "BEGIN RSA PRIVATE KEY",
    "AKIA",
)


def test_source_tree_has_no_embedded_private_keys() -> None:
    root = Path(__file__).resolve().parents[2]
    hits: list[str] = []
    for folder in (root / "core", root / "extension" / "src", root / "cli", root / "docs"):
        if not folder.exists():
            continue
        for path in folder.rglob("*"):
            if path.suffix.lower() not in {".py", ".ts", ".md", ".yaml", ".yml", ".json"}:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for needle in FORBIDDEN:
                if needle in text:
                    hits.append(f"{path}: {needle}")
    assert hits == []
