# Security model

## Password storage

- Algorithm: **Argon2id** (`argon2-cffi`)
- Random salt, 64 MiB memory, time cost 3, parallelism 2
- Hashes live in the per-user application data directory
- Policy YAML never stores hashes or plaintext
- Verification uses argon2-cffi's compare; exceptions never include the password
- Failed attempts apply a short monotonic backoff

## Authorization sessions

- Stored only in engine memory
- Expiry uses `time.monotonic()`
- Process restart → locked
- Durations: `once`, `5m`, `15m`, `1h`, `until_close`
- Sessions authorize `password` rules only, never `block`

## What this MVP protects

Operations the IDE adapter can observe:

- editor save
- create / delete / rename through VS Code file events
- CLI `evaluate` / policy changes

## What this MVP does not protect

- Terminal processes
- `python`, `node`, or other scripts
- External editors
- Other AI tools that write files outside this extension
- OS administrator / root users who can overwrite anything
- A compromised extension host

Those require a future local enforcement daemon. See [limitations.md](limitations.md) and [future.md](future.md).

## Accounts and isolation

Application data uses `platformdirs` (per OS user). Two OS accounts do not share hashes or audit logs. Tests isolate storage with `CODELOCK_DATA_DIR`.
