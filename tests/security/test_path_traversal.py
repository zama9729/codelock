from __future__ import annotations

import pytest

from codelock.exceptions import PathSecurityError, PolicyValidationError
from codelock.policy.models import Decision
from tests.helpers import write_policy


@pytest.mark.security
def test_evaluate_rejects_escape(manager, project) -> None:
    result = manager.evaluate(project, "../../outside.ts")
    assert result.decision is Decision.FAIL_CLOSED


@pytest.mark.security
def test_protect_rejects_escape(manager, project) -> None:
    with pytest.raises((PathSecurityError, PolicyValidationError)):
        manager.protect(project, "../../secret", mode="block")
