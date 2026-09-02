# CodeLock Production Readiness Report

Generated after security + UX rebuild. Status: **PARTIAL** — core engine enforced; platform limits remain.

| Feature | Status | Tests |
|---------|--------|-------|
| Protect actually protects | **PASS** | `test_protect_flows`, `test_content_vault` |
| Password verification | **PASS** | `test_password`, `test_content_vault` |
| View permission + encryption | **PASS** | `test_content_vault` |
| Edit/Rename/Delete permissions | **PASS** | `test_evaluator`, integration |
| Different passwords per file | **PASS** | `test_content_vault` |
| Password groups | **PARTIAL** | IPC `list_password_groups`; UI wired |
| Folder recursive encryption | **PARTIAL** | `rglob` on protect folder |
| Advanced rules | **PASS** | `test_policy_groups`, precedence tests |
| AI IDE read blocking | **PARTIAL** | FileGuard READ; disk stub when encrypted |
| AI search hiding | **NOT SUPPORTED** | No VS Code API to block workspace search |
| PowerShell `Get-Content` | **PARTIAL** | Stub when encrypted-at-rest |
| README denylist | **PASS** | `test_denylist` |
| No plaintext passwords stored | **PASS** | `test_password_security` |
| Offline / no cloud | **PASS** | No network in core path |
| Session until manually locked | **PASS** | default `manual` |
| Lock All | **PASS** | integration |
| Recovery key | **PASS** | `test_vault` |
| UI: 4 tabs, no duplicate Check | **PASS** | manual |
| Create Policy / Use Template | **PASS** | wired to `createPolicyFlow` |

## Known limitations

- VS Code/Cursor cannot intercept arbitrary OS process file access.
- AI tools that read disk directly see encrypted stubs only when View + encryption active.
- Encrypted virtual docs are view-oriented; in-place edit of vault files needs future working-copy flow.
- Workspace text search may still list protected **filenames** (not contents when encrypted).

## Security guarantees

- Password mode + View → AES-256-GCM vault; stub on original path.
- Argon2id for lock verification; PBKDF2-HKDF for content keys.
- Fail-closed authorization when engine unavailable (internal reads).
- README and `extension/` paths cannot be protected.

## Verify locally

```powershell
cd c:\Users\shaik\OneDrive\Desktop\Genesys_MyVersion\Codelock
python -m pytest
cd extension
npm run compile
node scripts/bundle-engine.js
```

Manual: Protect `src/test.ts` with View+Edit → `Get-Content` shows stub → unlock in IDE → `codelock read` works.
