# Data model

These are the logical objects implemented in the MVP. There is no SQL database.

```text
Project
 ├── project_id          sha256(resolved root)[:16]
 ├── root_path
 └── policy              .codelock/policy.yaml

ProtectionRule
 ├── path_pattern
 ├── mode
 ├── source_index
 └── specificity

AuthorizationSession     in-memory only
 ├── project_id
 ├── duration
 ├── created_monotonic
 └── expires_monotonic / remaining_uses

AuditEvent               ~/.…/CodeLock/audit/{id}/events.jsonl
 ├── timestamp
 ├── project_id
 ├── path
 ├── operation
 ├── result
 ├── mode
 ├── authorization
 ├── source
 └── reason
```

## On-disk layout

Platform application data (not hardcoded):

- Windows: `%LOCALAPPDATA%\CodeLock`
- macOS: `~/Library/Application Support/CodeLock`
- Linux: `~/.local/share/codelock`

```text
{app_data}/
    config/settings.json
    projects/{project_id}/meta.json
    audit/{project_id}/events.jsonl
    secrets/{project_id}/password.argon2
    logs/
```

Workspace:

```text
{project}/.codelock/policy.yaml
```
