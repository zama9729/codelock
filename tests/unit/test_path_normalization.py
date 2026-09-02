from __future__ import annotations

import os

import pytest

from codelock.exceptions import PathSecurityError
from codelock.storage.paths import (
    normalize_policy_pattern,
    project_id_for,
    project_relative_path,
)


def test_relative_path(project) -> None:
    assert project_relative_path(project, "src/payroll/SalaryCalculator.ts") == (
        "src/payroll/SalaryCalculator.ts"
    )


def test_absolute_path_inside_project(project) -> None:
    absolute = project / "src" / "open.ts"
    assert project_relative_path(project, absolute) == "src/open.ts"


def test_windows_separators(project) -> None:
    assert project_relative_path(project, "src\\payroll\\SalaryCalculator.ts") == (
        "src/payroll/SalaryCalculator.ts"
    )


def test_spaces_and_unicode(project) -> None:
    target = project / "src" / "pay roll" / "计算.ts"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("x")
    assert project_relative_path(project, target) == "src/pay roll/计算.ts"


def test_parent_escape_rejected(project) -> None:
    with pytest.raises(PathSecurityError):
        project_relative_path(project, "../../secret.txt")


def test_absolute_outside_rejected(project, tmp_path) -> None:
    outsider = tmp_path / "outside.txt"
    outsider.write_text("nope")
    with pytest.raises(PathSecurityError):
        project_relative_path(project, outsider)


def test_symlink_outside_rejected(project, tmp_path) -> None:
    target = tmp_path / "secret.txt"
    target.write_text("secret")
    link = project / "src" / "leak"
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available")
    with pytest.raises(PathSecurityError, match="Symlink"):
        project_relative_path(project, link)


def test_symlink_inside_allowed(project) -> None:
    real = project / "src" / "open.ts"
    link = project / "src" / "alias.ts"
    try:
        os.symlink(real, link)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available")
    assert project_relative_path(project, link) == "src/alias.ts"


def test_policy_pattern_rejects_traversal() -> None:
    with pytest.raises(PathSecurityError):
        normalize_policy_pattern("../etc/passwd")


def test_project_id_stable(project) -> None:
    assert project_id_for(project) == project_id_for(project)
