# Known limitations

## IDE-level, not OS-level

This MVP intercepts operations that travel through the VS Code/Cursor extension API and the CodeLock CLI. It does **not** install a filesystem filter driver, filesystem ACLs, or a background daemon.

A Python script, a terminal `rm`, or another editor can still change a protected file.

## Human vs AI

The host IDE does not expose a reliable "this edit came from an AI agent" signal. CodeLock therefore evaluates **all** IDE-observed modifications against policy. It does **not** label a source as AI unless that information is explicitly provided.

Temporary unlock exists so humans are not prompted on every keystroke after they have authorized a session.

## Symlinks

CodeLock does not follow symlink targets for protection matching.

- A symlink inside the project can be protected as that path.
- A symlink whose resolved target is outside the project is rejected (fail closed).
- External files are never treated as in-project because a symlink exists.

## Path comparison

On Windows, glob matching is case-insensitive. On macOS and Linux it is case-sensitive, matching typical filesystem defaults.

## Settings side effect

The extension does **not** write `files.readonlyInclude`. Locks are enforced by the engine on save/open, plus explorer decorations.

## Forgotten passwords

There is no recovery channel. Set a new password with `codelock set-password` or the IDE command. That does not change existing policy rules.
