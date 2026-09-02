from __future__ import annotations

import uuid

from codelock.policy.models import ProtectionMode


def test_list_policies_groups_by_policy_id(manager, project) -> None:
    pid = uuid.uuid4().hex[:16]
    first = manager.protect(
        project,
        "src/auth/login.ts",
        mode="password",
        password="secret-ok",
        policy_id=pid,
        policy_name="Auth Protection",
        description="Protect auth files",
    )
    manager.protect(
        project,
        "src/payroll/salary.ts",
        mode="password",
        password="secret-ok",
        policy_id=pid,
        policy_name="Auth Protection",
        lock_id=first.lock_id,
    )
    policies = manager.list_policies(project)
    named = [p for p in policies if p.get("policy_id") == pid]
    assert len(named) == 1
    assert named[0]["policy_name"] == "Auth Protection"
    assert named[0]["mode"] == ProtectionMode.PASSWORD.value
    assert len(named[0]["resources"]) == 2


def test_delete_policy_removes_rules(manager, project) -> None:
    pid = uuid.uuid4().hex[:16]
    manager.protect(
        project,
        "src/open.ts",
        mode="block",
        policy_id=pid,
        policy_name="Test Block",
    )
    removed = manager.delete_policy(project, pid)
    assert removed == 1
    assert manager.list_policies(project) == [] or not any(p.get("policy_id") == pid for p in manager.list_policies(project))


def test_delete_policy_removes_direct_rule_without_policy_id(manager, project) -> None:
    manager.protect(project, "src/open.ts", mode="block")
    policies = manager.list_policies(project)
    assert len(policies) == 1
    policy_id = str(policies[0]["policy_id"])
    assert policy_id.startswith("direct:")
    removed = manager.delete_policy(project, policy_id)
    assert removed == 1
    assert manager.list_policies(project) == []


def test_update_policy_renames_direct_rule(manager, project) -> None:
    manager.protect(project, "src/open.ts", mode="block", policy_name="readme")
    policies = manager.list_policies(project)
    policy_id = str(policies[0]["policy_id"])
    updated = manager.update_policy(
        project,
        policy_id,
        policy_name="README Protection",
        description="Never allow protected changes.",
    )
    assert updated == 1
    refreshed = manager.list_policies(project)
    assert refreshed[0]["policy_name"] == "README Protection"
    assert refreshed[0]["description"] == "Never allow protected changes."


def test_delete_policy_named_path_without_extension(manager, project) -> None:
    manager.protect(project, "readme", mode="block", policy_name="readme")
    policies = manager.list_policies(project)
    assert len(policies) == 1
    policy_id = str(policies[0]["policy_id"])
    assert policy_id == "direct:readme:block"
    removed = manager.delete_policy(project, policy_id)
    assert removed == 1
    assert manager.list_policies(project) == []


def test_resource_state_unprotected(manager, project) -> None:
    state = manager.resource_state(project, "src/open.ts")
    assert state["protected"] is False


def test_resource_state_password(manager, project) -> None:
    manager.protect(project, "src/auth/login.ts", mode="password", password="x")
    state = manager.resource_state(project, "src/auth/login.ts")
    assert state["protected"] is True
    assert state["mode"] == "password"
