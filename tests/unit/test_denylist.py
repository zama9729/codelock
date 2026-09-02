from __future__ import annotations

import pytest

from codelock.exceptions import AuthorizationError
from codelock.protection.denylist import is_protection_denied


def test_readme_denied() -> None:
    assert is_protection_denied("README.md")
    assert is_protection_denied("docs/README.md")


def test_extension_marketplace_denied() -> None:
    assert is_protection_denied("extension/README.md")
    assert is_protection_denied("extension/package.json")


def test_normal_source_allowed() -> None:
    assert not is_protection_denied("src/payment/service.ts")
    assert not is_protection_denied("config/production.json")


def test_protect_readme_rejected(manager, project) -> None:
    readme = project / "README.md"
    readme.write_text("# Project\n", encoding="utf-8")
    with pytest.raises(AuthorizationError):
        manager.protect(project, "README.md", mode="password", password="pw", actions=["read", "edit"])
