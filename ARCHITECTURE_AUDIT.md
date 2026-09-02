# CodeLock Architecture Audit

## Current architecture (post-rebuild)

```text
VS Code / Cursor Extension
  ├── FileGuard (open/save/edit/rename/delete)
  ├── EncryptedContentProvider (codelock:// virtual docs)
  ├── ProtectedFs (fail-closed reads for internal monitors)
  └── SetupPanel (Locks / Advanced Rules / History / Settings)

        ↓ JSON-RPC stdio

Python Protection Engine (core/codelock)
  ├── ProtectionManager — protect/unprotect/evaluate/read_content
  ├── authorize() — normalized access decisions
  ├── ContentVault — AES-256-GCM encrypted-at-rest
  ├── ContentKeyCache — derived keys during unlock sessions
  ├── Denylist — blocks README, extension/, .codelock/, etc.
  └── Policy engine — optional Advanced Rules (internal YAML)
```

## Problems identified (before this rebuild)

| Issue | Root cause |
|-------|------------|
| AI reads protected files | Plaintext on disk; no `read` in default rules; no `workspace.fs` gate |
| README destroyed | `encrypt_resource` replaced repo README with stub; no denylist |
| Protect Selected UI-only | Wizard worked but confused with policy dropdown; templates dead |
| Create Policy / Use Template broken | Handlers only switched tabs; `createPolicyFlow()` never called |
| Duplicate Check tabs | `simulate` and `security` both labeled "Check" |
| Policy-first UX | Users forced through policy concepts for simple file protect |
| PowerShell reads plaintext | Extension cannot hook `Get-Content`; only vault helps |
| False security | Editor-only blocks while disk remained readable |

## Security gaps (honest)

| Layer | Status |
|-------|--------|
| IDE open/save/rename/delete | **Enforced** via FileGuard + engine |
| IDE `workspace.fs` (extension code) | **Partial** — ProtectedFs fail-closed |
| AI agent disk reads (Cursor tools) | **Partial** — encrypted-at-rest when View protected |
| PowerShell `Get-Content` | **Partial** — stub only when encrypted |
| Git / external editors | **NOT PROTECTED** — documented |
| Admin / malware | **NOT PROTECTED** |

## Proposed architecture (implemented)

1. **Resource-first protection** — `protect()` writes rules + encrypts when password + View.
2. **Password groups** — `group_name` / `lock_id`; no visible policy ID for normal users.
3. **Denylist** — never encrypt README, `extension/`, marketplace files.
4. **Encrypted vault** — plaintext not on disk for protected View resources.
5. **Four-tab UI** — Locks, Advanced Rules, History, Settings.
6. **Fail-closed** — engine down → deny reads in monitors; close protected tabs.

## Migration strategy

- Existing `.codelock/policy.yaml` rules remain valid.
- Re-protect resources with View enabled to activate encryption.
- Manually restore any README that was previously stubbed (outside denylist now).
