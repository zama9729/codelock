# Architecture

CodeLock splits protection logic from IDE integration.

```text
VS Code / Cursor
       │
       ▼
TypeScript Extension
       │
       ▼
Local IPC (JSON-RPC over stdio)
       │
       ▼
Python Protection Engine
       │
 ┌─────┼─────┐
 ▼     ▼     ▼
Policy Security Audit
       │
       ▼
Local Storage
```

## Source of truth

All protection decisions are made in the Python engine (`core/codelock`).

The TypeScript extension is a thin adapter:

- commands, menus, status bar, tree view
- dialogs
- save/create/delete/rename interception
- spawning and talking to the engine

The CLI (`codelock` / `python -m codelock`) uses the same `ProtectionManager`.

## Process model

1. The extension starts `python -m codelock.main --stdio` as a child process.
2. Requests are newline-delimited JSON-RPC 2.0 on stdin/stdout.
3. Diagnostics go to stderr and the CodeLock output channel.
4. Temporary unlock sessions live only in that engine process.

If the engine exits, authorization is gone. Policy files and password hashes remain on disk.

## Fail-closed

If the engine is unavailable, the policy file is corrupt, or a path escapes the project, the engine returns `fail_closed` / `block`. The extension does not allow the operation through.

The engine never rewrites user source files as a side effect of a crash.
