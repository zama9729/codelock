from __future__ import annotations

import pytest

from codelock.policy.models import Decision
from codelock.policy.parser import PolicyParser
from tests.helpers import write_policy


@pytest.mark.parametrize(
    "text",
    [
        "version: 1\nrules:\n  - path: src/open.ts\n    mode: not-a-mode\n",
        "version: 1\nrules:\n  - resources: []\n    mode: block\n",
        "version: 1\nrules:\n  - path: src/open.ts\n    actions: [modify]\n    mode: block\n",
        "version: 1\nrules:\n  - path: src/open.ts\n    password: secret\n    mode: block\n",
    ],
)
def test_malformed_policy_never_evaluates_as_allow_on_protected_path(manager, project, text: str) -> None:
  path = project / ".codelock" / "policy.yaml"
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(text, encoding="utf-8")
  result = manager.evaluate(project, "src/open.ts")
  assert result.decision in {Decision.FAIL_CLOSED, Decision.BLOCK, Decision.REQUIRE_PASSWORD, Decision.WARN}


def test_parser_rejects_secret_keys_in_policy() -> None:
  with pytest.raises(Exception):
    PolicyParser().parse_text("version: 1\npassword: hunter2\nrules: []\n")


def test_random_garbage_yaml_fail_closed(manager, project) -> None:
  path = project / ".codelock" / "policy.yaml"
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text("{{{{not yaml at all", encoding="utf-8")
  assert manager.evaluate(project, "src/open.ts").decision is Decision.FAIL_CLOSED
