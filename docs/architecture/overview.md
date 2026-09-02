# Architecture overview

```text
IDE
 ↓
TypeScript Extension
 ↓
Local IPC (JSON-RPC over stdio)
 ↓
Python Core
 ↓
Policy Engine → Authorization → Audit → Local Storage
```

The Python package `codelock` is the source of truth. The VS Code/Cursor extension and CLI are adapters.

Policy files live at `{project}/.codelock/policy.yaml`. Secrets live under the OS application-data directory (`platformdirs`). Sessions are in-memory.

See also [../architecture.md](../architecture.md) and [../ipc.md](../ipc.md).
