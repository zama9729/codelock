# CodeLock — Complete User Guide

**Version 0.2.0** · Offline-first file protection for developers  
**Concept:** File → Protection → Policy

![Code on screen](https://images.unsplash.com/photo-1555949963-aa79dcee981c?w=1200&q=80)

---

## Table of contents

1. [What is CodeLock?](#1-what-is-codelock)
2. [Pros and cons](#2-pros-and-cons)
3. [What you need](#3-what-you-need)
4. [Installation (step by step)](#4-installation-step-by-step)
5. [First-time setup](#5-first-time-setup)
6. [Protect a single file](#6-protect-a-single-file)
7. [Protect multiple files](#7-protect-multiple-files)
8. [Protect a folder](#8-protect-a-folder)
9. [Unlock a protected file](#9-unlock-a-protected-file)
10. [Remove protection](#10-remove-protection)
11. [Policies — create, apply, templates](#11-policies--create-apply-templates)
12. [Check tab (simulate)](#12-check-tab-simulate)
13. [History tab (audit)](#13-history-tab-audit)
14. [Password backup](#14-password-backup)
15. [AI and agent protection](#15-ai-and-agent-protection)
16. [CLI usage](#16-cli-usage)
17. [Policy file (advanced)](#17-policy-file-advanced)
18. [Protection modes explained](#18-protection-modes-explained)
19. [Complete limitations](#19-complete-limitations)
20. [Security and privacy summary](#20-security-and-privacy-summary)
21. [Troubleshooting](#21-troubleshooting)
22. [Examples for a real project](#22-examples-for-a-real-project)

---

## 1. What is CodeLock?

CodeLock is a **local** tool that protects source files in your IDE (VS Code or Cursor). When something tries to change a protected file, CodeLock asks for a password, warns you, or blocks the change — according to rules you set.

- **No cloud.** No account. No telemetry. Works offline.
- **One engine** (Python) makes every decision. The extension UI cannot bypass it.
- **Policies** are reusable named rules (e.g. “Payroll Protection”) you apply to files or folders.

```
Your file  →  Protection (Password / Ask Before Changes / Block)  →  Policy (optional named group)
```

---

## 2. Pros and cons

### Pros

| Benefit | Details |
|--------|---------|
| **Simple workflow** | Right-click → Protect File → choose Password → done |
| **Policy-driven** | Reusable policies; templates for secrets, source code, etc. |
| **Per-file passwords** | Lock `salary.ts` with one password, `login.ts` with another |
| **AI-aware blocking** | Wrong password 3 times → edit skipped + summary you can paste into chat |
| **Offline** | No internet required for lock, unlock, policy, or audit |
| **Strong passwords** | Argon2id hashes stored locally — never in policy YAML |
| **Audit trail** | Local log of lock/unlock/block events (no passwords logged) |
| **Password backup** | Encrypted vault export — not plain Notepad |
| **CLI + IDE** | Same engine for terminal and editor |
| **Fail-closed** | Corrupt policy or engine down → protected operations denied |

### Cons

| Limitation | Details |
|-----------|---------|
| **IDE-level only** | Cannot stop `git`, terminal `rm`, or another editor by itself |
| **No AI attribution** | Cannot reliably tell human vs AI; all IDE edits are evaluated |
| **Policy file unsigned** | Anyone with repo write access can edit `.codelock/policy.yaml` |
| **No password recovery** | Forgot password = set new locks; old hashes are not recoverable |
| **Sessions in memory** | Unlock expires when engine restarts or IDE reloads |
| **Windows symlinks** | Some symlink scenarios skipped in tests |
| **Not OS-wide** | No kernel driver or filesystem ACL enforcement in this version |

---

## 3. What you need

- **Windows 10/11**, macOS, or Linux
- **Python 3.11+** (tested on 3.14)
- **VS Code 1.85+** or **Cursor** with extension support
- **Node.js 18+** (only if building the extension from source)

---

## 4. Installation (step by step)

### Step 1 — Install Python dependencies

Open a terminal in the project folder:

```bash
cd C:\Users\shaik\OneDrive\Desktop\Genesys_MyVersion\Codelock
python -m pip install -e ".[dev]"
```

Verify:

```bash
python -m codelock version
```

Expected: a version string (e.g. `0.1.6` or newer).

### Step 2 — Install the extension (VSIX)

1. Open **VS Code** or **Cursor**
2. Press `Ctrl+Shift+P` → type **Install from VSIX**
3. Select: `extension\codelock-0.2.0.vsix`
4. Click **Reload Window** when prompted

Or from terminal:

```bash
cursor --install-extension extension\codelock-0.2.0.vsix
```

### Step 3 — Open your project folder

**File → Open Folder** → choose your code project (not the CodeLock repo unless you are testing CodeLock itself).

### Step 4 — Confirm CodeLock is running

- Status bar (bottom): **CodeLock** or **N Protected**
- Click it → CodeLock panel opens
- If you see “engine unavailable” → **CodeLock: Retry Engine** or check Python path in settings

### Step 5 — Set Python path (if needed)

**Settings** → search `codelock.pythonPath` → set full path to your Python executable if `python` is not on PATH.

---

## 5. First-time setup

1. Open CodeLock panel (status bar or **CodeLock: Open CodeLock**)
2. Go to **Policies** tab → **Set backup password** (recommended)
3. Protect one test file (see next section)
4. Try **Check** tab on that file to see `PASSWORD REQUIRED`
5. Open **History** to confirm events appear

---

## 6. Protect a single file

**Example:** protect `README.md`

1. In Explorer, **right-click** `README.md`
2. **CodeLock → Protect File**
3. Choose **Password** — “Require authorization before changes”
4. Enter password twice
5. Optional: choose **Save as Policy** and name it (e.g. `Docs Protection`)

**Result:** File shows as protected in the Locks tab. Editing without unlock prompts for password.

---

## 7. Protect multiple files

1. In Explorer, **Ctrl+click** several files (e.g. 5 files)
2. **Right-click → CodeLock → Protect File**
3. Choose **Password**, **Ask Before Changes**, or **Block**
4. Set password if needed
5. Optional: **Save as Policy**

All selected files share one protection mode (and one password if Password mode).

---

## 8. Protect a folder

**Example:** protect everything under `src/payroll/`

1. Right-click folder **`src/payroll`**
2. **CodeLock → Protect Folder**
3. Choose **Password**
4. Set password

Internally CodeLock uses a glob (`src/payroll/**`). You never need to type globs in the normal UI.

---

## 9. Unlock a protected file

**Unlock** = temporary permission to edit (not permanent removal).

1. Open the file OR right-click → **CodeLock → Unlock File**
2. Enter the **lock password**
3. Edit freely until you **Lock Again** or close the IDE

**Note:** Unlock does **not** remove the policy. Use **Remove Protection** for that.

---

## 10. Remove protection

**Permanent** — file is no longer protected.

1. Right-click file → **CodeLock → Remove Protection**
2. Confirm dialog
3. Enter password (required for Password-protected files)

---

## 11. Policies — create, apply, templates

### Create a policy

1. Open CodeLock → **Policies** tab
2. Click **+ Create Policy**
3. Enter name: e.g. `Payroll Protection`
4. Description (optional): `Require authorization before changing payroll files`
5. Choose protection: **Password** / **Ask Before Changes** / **Block**
6. Select files or folders to apply to
7. Click through to finish

### Apply an existing policy

1. **Policies** tab → find card (e.g. Payroll Protection)
2. Click **Apply**
3. Select more files or folders
4. Enter password if the policy uses Password mode

### Policy templates

Under **Policy Templates**:

| Template | Use for |
|----------|---------|
| Password protect | Selected paths need password |
| Ask before edit | Confirm before changes |
| Hard block | No edits allowed |
| Protect secrets | `.env`, keys, credentials |
| Protect source | Everything under `src/` |

Click **Use Template** → pick files/folders → enter password if needed.

### Conflicts

If a file already has protection and you apply a different one:

- Dialog: **Replace Existing** / **Keep Current** / **Cancel**
- No silent overrides

---

## 12. Check tab (simulate)

Test without changing files:

1. **Check** tab
2. Path: `src/payroll/salary.ts`
3. Action: **Edit**
4. **Check**

Example result:

```text
PASSWORD REQUIRED
Policy: Payroll Protection
Reason: Payroll files require authorization before changes.
```

This uses the **same engine** as real saves.

---

## 13. History tab (audit)

- Local log only (your machine)
- Shows: time, operation, path, result (AUTHORIZED, BLOCKED, etc.)
- **Never** logs passwords

---

## 14. Password backup

**Policies** tab → **Password backup**:

1. **Set backup password** — once per project
2. New lock passwords saved encrypted automatically
3. **View my passwords** — inside CodeLock only (not Notepad)
4. **Download encrypted backup** — `.clvault` file; useless without backup password

---

## 15. AI and agent protection

When AI (or any tool) tries to save a password-locked file:

1. CodeLock prompts for password (up to **3 attempts**)
2. Wrong password → change is **reverted/skipped**
3. Summary appears: *“CodeLock blocked N protected file edit(s)”*
4. **Copy summary** → paste into AI chat so it knows what was skipped

CodeLock does **not** inject text into the AI’s final response automatically — use the copied summary.

---

## 16. CLI usage

From project root:

```bash
# Status
python -m codelock status

# Protect (password mode — set password on first password rule)
python -m codelock protect src/payroll/salary.ts --mode password

# Unlock 15 minutes
python -m codelock unlock --duration 15m --path src/payroll/salary.ts

# Remove protection (prompts for password)
python -m codelock unprotect src/payroll/salary.ts

# Simulate
python -m codelock policy simulate src/payroll/salary.ts --action edit

# Audit
python -m codelock audit --limit 20
```

---

## 17. Policy file (advanced)

Location: `{project}/.codelock/policy.yaml`

```yaml
version: 1
name: CodeLock
enabled: true
rules:
  - path: "src/payroll/**"
    mode: password
    policy_name: "Payroll Protection"
    policy_id: "a1b2c3d4e5f67890"
  - path: "src/database/migrations/**"
    mode: block
    policy_name: "Database Protection"
  - path: "src/components/**"
    mode: allow
```

**Never put passwords in this file.**

---

## 18. Protection modes explained

| Mode | User label | Behavior |
|------|------------|----------|
| `password` | **Password** | Must enter password to open/edit (after unlock session expires) |
| `warn` | **Ask Before Changes** | Modal confirm before edit |
| `block` | **Block** | Edits denied — even with password |
| `allow` | **Allow** | Explicit allow (advanced) |

**Block** cannot be unlocked. Use only when you truly want zero edits.

---

## 19. Complete limitations

### Not guaranteed

1. **Arbitrary OS processes** — shell scripts, Task Scheduler, other apps can still write files
2. **Terminal bypass** — `echo x > file.ts`, `git checkout`, `rm` are outside IDE hooks
3. **Other editors** — Vim, Notepad, another VS Code window without CodeLock
4. **Admin / root** — elevated users can bypass IDE-level controls
5. **Compromised OS or extension host** — attacker with full control can disable CodeLock
6. **Unsigned policy** — `.codelock/policy.yaml` can be edited by anyone with repo write access
7. **AI vs human** — no reliable “this edit was from AI” signal; all IDE edits evaluated equally
8. **Password recovery** — no reset email; forgotten lock passwords cannot be recovered from hash
9. **Cross-machine sync** — passwords and audit are per-machine user data directory
10. **Symlinks** — external symlink targets rejected; matching does not follow symlinks for rules
11. **Case sensitivity** — Windows matching is case-insensitive; Linux/macOS case-sensitive
12. **Engine restart** — temporary unlock sessions cleared when engine process restarts
13. **Marketplace / unsigned extension** — install VSIX you trust only

### What IS guaranteed (within scope)

- IDE-observed open/save/create/delete/rename evaluated by engine
- Fail-closed on corrupt policy, unknown actions, path traversal escapes
- Passwords stored as Argon2id only
- No network calls for core operations
- Check tab matches live enforcement

---

## 20. Security and privacy summary

| Item | Stored where | In git? |
|------|--------------|--------|
| Policy rules | `.codelock/policy.yaml` | Yes (safe — no secrets) |
| Password hashes | `%LOCALAPPDATA%\CodeLock` (Windows) | **No** |
| Audit log | User data directory | **No** |
| Password backup vault | Encrypted in user data | **No** |

No telemetry. No source code uploaded.

---

## 21. Troubleshooting

| Problem | Fix |
|---------|-----|
| Engine unavailable | `CodeLock: Retry Engine`; check Python; set `codelock.pythonPath` |
| Gray extension icon | Reinstall latest VSIX (0.2.0+); real PNG icon |
| Still says Locked after unlock | Refresh panel; check correct password for that file’s lock |
| CLI `unprotect` fails | Password required for password-protected rules |
| Policy not applied | Check **Check** tab; verify path matches rule |
| Forgot password | Cannot recover; remove old rules with project password if set, or reset |

**Reset everything (destructive):**

Command palette → **CodeLock: Reset** → enter password → confirms removal of all rules.

---

## 22. Examples for a real project

Suggested layout:

```text
my-app/
  README.md
  src/
    auth/login.ts      ← PASSWORD policy "Auth"
    payroll/salary.ts  ← PASSWORD policy "Payroll"
    payroll/tax.ts
    ui/dashboard.ts    ← ALLOW (or unprotected)
  db/migrations/001.sql  ← BLOCK policy "Database"
```

### Example workflow

1. Create policy **Auth** → Password → `src/auth/**`
2. Create policy **Payroll** → Password → `src/payroll/**`
3. Create policy **Database** → Block → `db/migrations/**`
4. **Check** `src/payroll/salary.ts` + Edit → `PASSWORD REQUIRED`
5. **Check** `db/migrations/001.sql` + Edit → `BLOCK`
6. Let AI edit `src/ui/dashboard.ts` → allowed
7. AI tries `src/auth/login.ts` → password prompt → 3 fails → blocked summary

---

## Quick reference card

```
RIGHT-CLICK FILE
  CodeLock → Protect File → Password → [Protect]

RIGHT-CLICK PROTECTED FILE
  CodeLock → Unlock File → [password]

REMOVE FOREVER
  CodeLock → Remove Protection → confirm → [password]

MANAGE RULES
  CodeLock → Manage Policies
```

---

**CodeLock** — powerful under the hood, simple on the surface.  
MIT License · Offline by default · Secure by design

*Guide generated for CodeLock 0.2.0. Images via [Unsplash](https://unsplash.com).*
