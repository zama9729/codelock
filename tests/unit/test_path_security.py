from __future__ import annotations

import pytest

from codelock.exceptions import PathSecurityError
from codelock.storage.paths import normalize_policy_pattern, project_relative_path


@pytest.mark.security
def test_dotdot_in_absolute_join(project, tmp_path) -> None:
    with pytest.raises(PathSecurityError):
        project_relative_path(project, project / ".." / tmp_path.name / "x")


@pytest.mark.security
def test_windows_drive_policy_rejected() -> None:
    with pytest.raises(PathSecurityError):
        normalize_policy_pattern("C:/Windows/System32")


@pytest.mark.security
def test_tilde_policy_rejected() -> None:
    with pytest.raises(PathSecurityError):
        normalize_policy_pattern("~/secrets")
