"""CodeLock CLI. All decisions come from the Python protection engine."""

from __future__ import annotations

import sys
from pathlib import Path

import click

from codelock import __version__
from codelock.exceptions import CodeLockError
from codelock.protection.manager import ProtectionManager

_MANAGER: ProtectionManager | None = None


def get_manager() -> ProtectionManager:
    global _MANAGER
    if _MANAGER is None:
        _MANAGER = ProtectionManager()
    return _MANAGER


def _project_root(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    return Path.cwd().resolve()


def _fail(exc: CodeLockError) -> None:
    click.echo(exc.user_message, err=True)
    raise SystemExit(2)


@click.group()
@click.version_option(__version__, prog_name="codelock")
def cli() -> None:
    """Offline-first source-code protection."""


@cli.command()
@click.argument("path")
@click.option("--project", "project_root", default=None)
@click.option("--password", default=None, help="Required for encrypted or password-protected files.")
def read(path: str, project_root: str | None, password: str | None) -> None:
    """Read a protected file through CodeLock (decrypts when encrypted at rest)."""
    secret = password
    try:
        payload = get_manager().read_content(
            _project_root(project_root),
            path,
            password=secret,
            source="cli",
        )
    except CodeLockError as exc:
        if secret is None and "password" in exc.user_message.lower():
            secret = click.prompt("Password", hide_input=True)
            try:
                payload = get_manager().read_content(
                    _project_root(project_root),
                    path,
                    password=secret,
                    source="cli",
                )
            except CodeLockError as retry_exc:
                _fail(retry_exc)
        else:
            _fail(exc)
    click.echo(str(payload.get("content", "")))


@cli.command("check")
@click.option("--project", "project_root", default=None)
def check_protection(project_root: str | None) -> None:
    """Run a local CodeLock security check for the project."""
    try:
        report = get_manager().security_check(_project_root(project_root))
    except CodeLockError as exc:
        _fail(exc)
    click.echo("CodeLock Security Check")
    click.echo("=" * 24)
    for item in report.get("checks", []):
        if not isinstance(item, dict):
            continue
        mark = "✓" if item.get("ok") else "⚠"
        click.echo(f"{mark} {item.get('name', 'check')}: {item.get('detail', '')}")
    click.echo(f"Encrypted resources: {report.get('encrypted_count', 0)}")
    click.echo(f"Protection rules: {report.get('rule_count', 0)}")


@cli.command()
@click.argument("path")
@click.option("--mode", type=click.Choice(["allow", "warn", "password", "block"]), default="password")
@click.option("--project", "project_root", default=None, help="Project root. Defaults to the current directory.")
@click.option("--password", default=None, help="Password for this resource (required for encryption at rest).")
@click.option(
    "--action",
    "actions",
    multiple=True,
    type=click.Choice(["read", "edit", "create", "delete", "rename"]),
    help="Protected actions. Repeat for multiple. Defaults to all for password mode.",
)
def protect(path: str, mode: str, project_root: str | None, password: str | None, actions: tuple[str, ...]) -> None:
    """Add a protection rule for a file, folder, or glob."""
    action_list = list(actions) if actions else None
    try:
        rule = get_manager().protect(
            _project_root(project_root),
            path,
            mode=mode,
            source="cli",
            password=password,
            actions=action_list,
        )
    except CodeLockError as exc:
        _fail(exc)
    click.echo(f"Protected {rule.path} ({rule.mode.value})")


@cli.command()
@click.argument("path")
@click.option("--project", "project_root", default=None)
@click.option("--password", default=None, help="Required when removing a password-protected rule.")
def unprotect(path: str, project_root: str | None, password: str | None) -> None:
    """Remove a protection rule."""
    secret = password if password is not None else click.prompt("Password", hide_input=True)
    try:
        removed = get_manager().unprotect(
            _project_root(project_root), path, source="cli", password=secret
        )
    except CodeLockError as exc:
        _fail(exc)
    click.echo("Removed protection rule." if removed else "No matching protection rule.")


@cli.command()
@click.option("--project", "project_root", default=None)
def lock(project_root: str | None) -> None:
    """Clear temporary authorization for the project."""
    try:
        get_manager().lock(_project_root(project_root), source="cli")
    except CodeLockError as exc:
        _fail(exc)
    click.echo("Project locked.")


@cli.command()
@click.option("--duration", type=click.Choice(["once", "5m", "15m", "30m", "1h", "4h", "until_close", "manual"]), default="manual")
@click.option("--project", "project_root", default=None)
@click.option("--password", default=None, help="Prefer an interactive prompt. Avoid shell history.")
@click.option("--path", "target", default=None, help="Unlock one file or folder. Omit to unlock the whole project.")
def unlock(duration: str, project_root: str | None, password: str | None, target: str | None) -> None:
    """Authorize password-protected modifications for a limited time."""
    secret = password if password is not None else click.prompt("Password", hide_input=True)
    try:
        session = get_manager().unlock(
            _project_root(project_root),
            secret,
            duration=duration,
            source="cli",
            path=target,
        )
    except CodeLockError as exc:
        _fail(exc)
    click.echo(f"Unlocked ({session['duration']}).")


@cli.command()
@click.option("--project", "project_root", default=None)
def status(project_root: str | None) -> None:
    """Show protection status for the project."""
    try:
        info = get_manager().status(_project_root(project_root))
    except CodeLockError as exc:
        _fail(exc)
    click.echo(f"Project: {info.root_path}")
    click.echo(f"Policy:  {info.policy_path}")
    click.echo(f"Rules:   {info.rule_count}  (password={info.password_count} warn={info.warn_count} block={info.block_count} allow={info.allow_count})")
    click.echo(f"Unlocked: {'yes' if info.unlocked else 'no'}")
    click.echo(f"Password: {'set' if info.has_password else 'not set'}")
    for rule in info.rules:
        click.echo(f"  {rule['mode']:8} {rule['path']}")


@cli.command()
@click.option("--project", "project_root", default=None)
@click.option("--limit", default=20, show_default=True)
def audit(project_root: str | None, limit: int) -> None:
    """Show recent local audit events."""
    try:
        events = get_manager().audit(_project_root(project_root), limit=limit)
    except CodeLockError as exc:
        _fail(exc)
    if not events:
        click.echo("No audit events.")
        return
    for event in events:
        click.echo(event.format_human())
        click.echo("-" * 32)


@cli.group()
def policy() -> None:
    """Policy file operations."""


@policy.command("validate")
@click.option("--project", "project_root", default=None)
def policy_validate(project_root: str | None) -> None:
    """Validate the project policy file."""
    try:
        result = get_manager().validate_policy(_project_root(project_root))
    except CodeLockError as exc:
        _fail(exc)
    if result.ok:
        click.echo("Policy is valid.")
        for issue in result.issues:
            click.echo(f"{issue.level}: {issue.message}")
        return
    for issue in result.issues:
        click.echo(f"{issue.level}: {issue.message}", err=True)
    raise SystemExit(2)


@policy.command("simulate")
@click.argument("path")
@click.option("--action", default="edit", show_default=True)
@click.option("--project", "project_root", default=None)
def policy_simulate(path: str, action: str, project_root: str | None) -> None:
    """Explain the effective decision for a path and action."""
    try:
        result = get_manager().simulate(_project_root(project_root), path, action=action)
    except CodeLockError as exc:
        _fail(exc)
    click.echo(result.explanation())


@cli.command("set-password")
@click.option("--project", "project_root", default=None)
def set_password(project_root: str | None) -> None:
    """Create or rotate the project password (never stored in the policy file)."""
    first = click.prompt("New password", hide_input=True)
    second = click.prompt("Confirm password", hide_input=True)
    if first != second:
        click.echo("Passwords do not match.", err=True)
        raise SystemExit(2)
    try:
        get_manager().set_password(_project_root(project_root), first, source="cli")
    except CodeLockError as exc:
        _fail(exc)
    click.echo("Password saved to local secret storage.")


@cli.command("clear-password")
@click.option("--project", "project_root", default=None)
def clear_password(project_root: str | None) -> None:
    """Delete the local project password hash."""
    try:
        removed = get_manager().clear_password(_project_root(project_root), source="cli")
    except CodeLockError as exc:
        _fail(exc)
    click.echo("Password removed." if removed else "No password was stored.")


@cli.command()
@click.option("--project", "project_root", default=None)
@click.option("--password", default=None, help="Required when any locks exist.")
@click.confirmation_option(prompt="Remove all CodeLock rules and the local password?")
def reset(project_root: str | None, password: str | None) -> None:
    """Remove protection rules and the local password."""
    secret = password if password is not None else click.prompt("Password", hide_input=True)
    try:
        get_manager().reset(_project_root(project_root), source="cli", password=secret)
    except CodeLockError as exc:
        _fail(exc)
    click.echo("CodeLock reset complete.")


@cli.command()
def version() -> None:
    """Print the engine version."""
    click.echo(get_manager().version())


def main(argv: list[str] | None = None) -> None:
    args = argv if argv is not None else sys.argv[1:]
    cli.main(args=args, standalone_mode=True)


if __name__ == "__main__":
    main()
