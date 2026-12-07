# CodeLock



Protect files and folders from accidental or unauthorized access in VS Code and Cursor.



**Offline-first.** No cloud account. No telemetry. Passwords and protected content never leave your machine.



## What CodeLock does



| Layer | Protection |

|-------|------------|

| **IDE** | Blocks open/edit/rename/delete without authorization |

| **Encrypted storage** | When View is protected, plaintext is stored in `.codelock/vault/` — disk shows a stub only |

| **CLI** | `codelock read`, `protect`, `unlock`, `check` |



## What CodeLock does NOT do



- Cannot intercept arbitrary PowerShell `Get-Content` **unless** the file is encrypted-at-rest (then only a stub is visible)

- Cannot block Git, other editors, or external processes universally

- Cannot hide filenames from workspace search (contents stay protected when encrypted)



## Quick start



1. Open a project folder

2. Press **Ctrl+Alt+L** (Mac: **Cmd+Alt+L**)

3. On **Locks**: select files → **Protect selected**

4. Choose password group + permissions → **Protect**



## Navigation



- **Locks** — main screen (protect / unlock)

- **Advanced Rules** — optional glob automation

- **History** — local audit log

- **Settings** — sessions, recovery, protection check



## Safety



CodeLock **refuses to protect** `README.md`, `extension/`, and other repository metadata paths so documentation is never replaced with an encrypted stub.



## Requirements



- Python 3.11+

- VS Code 1.85+ or Cursor



## Install



- [VS Marketplace](https://marketplace.visualstudio.com/items?itemName=codelock.codelock) — `codelock.codelock` (40 installs / 269 downloads as of 2026-12-07)

- [Open VSX](https://open-vsx.org/extension/codelock-protect/codelock) — `codelock-protect.codelock` (2,040 downloads as of 2026-12-07)



## CLI



```bash

codelock protect src/secrets/api.ts --password '***' --action read --action edit

codelock unlock src/secrets/api.ts

codelock read src/secrets/api.ts

codelock check

codelock status

```



## License



MIT

