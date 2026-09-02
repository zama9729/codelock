from __future__ import annotations

from click.testing import CliRunner

from codelock.cli.commands import cli
from tests.helpers import write_policy


def test_cli_status_and_protect(manager, project, monkeypatch) -> None:
    from codelock.cli import commands as commands_mod

    monkeypatch.setattr(commands_mod, "_MANAGER", manager)
    runner = CliRunner()
    write_policy(project, "version: 1\nrules: []\n")
    result = runner.invoke(cli, ["status", "--project", str(project)])
    assert result.exit_code == 0
    assert "Rules" in result.output

    manager.set_password(project, "cli-pass")
    protected = runner.invoke(
        cli,
        ["protect", "src/auth/login.ts", "--mode", "password", "--project", str(project)],
    )
    assert protected.exit_code == 0
    assert "Protected" in protected.output

    unlocked = runner.invoke(
        cli,
        ["unlock", "--duration", "once", "--project", str(project), "--password", "cli-pass"],
    )
    assert unlocked.exit_code == 0

    locked = runner.invoke(cli, ["lock", "--project", str(project)])
    assert locked.exit_code == 0

    version = runner.invoke(cli, ["version"])
    assert version.exit_code == 0
    assert version.output.strip()

    audit = runner.invoke(cli, ["audit", "--project", str(project), "--limit", "5"])
    assert audit.exit_code == 0

    valid = runner.invoke(cli, ["policy", "validate", "--project", str(project)])
    assert valid.exit_code == 0
    simulated = runner.invoke(
        cli,
        ["policy", "simulate", "src/auth/login.ts", "--project", str(project)],
    )
    assert simulated.exit_code == 0
