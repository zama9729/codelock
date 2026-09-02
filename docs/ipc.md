# Local IPC

## Choice

CodeLock uses **JSON-RPC 2.0 over child-process stdio**.

It does **not** bind TCP, including `127.0.0.1`, and never binds `0.0.0.0`.

| Option | Why not for MVP |
| --- | --- |
| localhost HTTP | Extra port, firewall prompts, accidental remote exposure if misbound |
| Unix socket + Windows named pipe | Correct but more moving parts for a 1:1 parent/child link |
| stdio JSON-RPC | Local, parent-only, cross-platform, no network |

The only process that can talk to the engine is the parent that created it (the IDE or a test harness).

## Framing

One JSON object per line.

```json
{"jsonrpc":"2.0","id":1,"method":"evaluate","params":{"project_root":"...","path":"...","operation":"MODIFY","source":"ide"}}
```

```json
{"jsonrpc":"2.0","id":1,"result":{"decision":"require_password","mode":"password","reason":"Authorization required."}}
```

## Methods

`evaluate`, `protect`, `unprotect`, `change_protection`, `set_password`, `verify_password`, `unlock`, `lock`, `status`, `audit`, `policy_validate`, `version`, `ping`

Passwords appear only as RPC parameters and are never written to logs, policy files, or audit records.
