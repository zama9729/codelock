# Threat model

CodeLock is an IDE/CLI policy engine. It is **not** an OS security boundary.

## What it protects

IDE-observed save/create/delete/rename (and optional open) plus CLI `evaluate`. Decisions come only from the local Python engine.

## What it does not protect

Privileged OS processes, other editors, raw terminal writes, a compromised extension host, or a malicious kernel. Those are **NOT GUARANTEED**.

## Threats

| Threat | Attack | Current protection | Residual risk | Mitigation |
| --- | --- | --- | --- | --- |
| AI coding agent | Edits a protected file through the IDE | Policy + FileGuard fail-closed | Agent using a non-IDE writer | Document IDE-only scope |
| Accidental developer edit | Save on a locked path | Password / warn / block | Human knows the password | Per-file passwords; BLOCK cannot unlock |
| Path traversal | `../` or absolute paths | Rejected, fail closed | None for evaluate() | Project-boundary checks |
| Symlink escape | Link to outside the repo | Rejected if real target is outside | TOCTOU if the link changes after check | Document; resolve on evaluate |
| Corrupt policy | Broken YAML / unknown version | Fail closed | User must fix the file | Never silent-rewrite |
| IPC attacker | Malformed / huge JSON on stdio | Size cap, schema, timeouts | Anyone who can write the child stdin | Stdio only; no TCP |
| Stolen hash file | Copy Argon2 hash from app data | Argon2id + salt; no plaintext | Offline cracking of a weak password | Strong passwords; OS account isolation |
| Policy file edit | Developer/AI edits `.codelock/policy.yaml` | File is unsigned configuration | Anyone with write access can weaken rules | Document; optional future signing |
| Engine down | Crash or timeout | Extension denies the operation | User retries | Never convert BLOCK/PASSWORD to ALLOW |
| Project mix-up | Session from project A used on B | project_id from resolved root | Same if two roots hash-collide (2^64) | SHA-256 truncated id |
| Unlock scope | Unlock one file unlocking the repo | Sessions keyed by lock_id | Legacy project-wide password still exists | New locks use per-resource hashes |
| Logs | Password in audit | Redaction + never pass secrets into events | User pastes a password into a path | Path is a filename, not a secret store |
| Network exfil | Upload source | No HTTP client in core or extension runtime | Host IDE telemetry is separate | See PRIVACY.md |

## Honest non-goals

- Not guaranteed against admin/root.
- Not guaranteed against another process that writes the file directly.
- Policy YAML is not cryptographically signed.
- IPC is stdio to a child process, not a Unix socket or named pipe. That is local, not public, but it is not OS-authenticated IPC.
