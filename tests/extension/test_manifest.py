from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "extension" / "package.json"


def test_extension_manifest_has_required_contributions() -> None:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    commands = {item["command"] for item in data["contributes"]["commands"]}
    required = {
        "codelock.protectFile",
        "codelock.protectFolder",
        "codelock.protectResource",
        "codelock.unprotect",
        "codelock.removeProtection",
        "codelock.changeProtection",
        "codelock.lock",
        "codelock.lockAgain",
        "codelock.unlock",
        "codelock.unlockFile",
        "codelock.managePolicies",
        "codelock.showPanel",
        "codelock.reset",
        "codelock.showAudit",
    }
    assert required.issubset(commands)
    assert data["engines"]["vscode"].startswith("^1.")
    assert data["main"] == "./out/extension.js"


def test_extension_compiles_to_js() -> None:
    compiled = ROOT / "extension" / "out" / "extension.js"
    assert compiled.is_file(), "Run npm --prefix extension run compile"


def test_extension_sources_exist() -> None:
    src = ROOT / "extension" / "src"
    for name in (
        "extension.ts",
        "engineClient.ts",
        "commands.ts",
        "fileGuard.ts",
        "statusBar.ts",
        "treeView.ts",
        "ui/setupPanel.ts",
        "ui/passwordPanel.ts",
        "ui/studioView.ts",
        "ui/presets.ts",
        "matching.ts",
        "labels.ts",
        "policyService.ts",
        "protectionDialog.ts",
        "contextState.ts",
    ):
        assert (src / name).is_file()
