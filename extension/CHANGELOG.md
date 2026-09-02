# Changelog

## 0.7.0

- **Fix false blocks** — unprotected files (e.g. test files) are no longer reverted when Cursor agent mode is active or the engine is slow to respond
- Protection denylist — cannot encrypt `README.md`, `extension/`, or other repo metadata
- Password groups in Protect dialog; Locks UI simplified (4 tabs)
- Folder recursive encryption when protecting a directory with View permission
- Create Policy / Use Template wired to real flows

## 0.6.0

- **Encrypted at rest** for password-protected files when View is enabled (AES-256-GCM vault)
- Central `authorize()` decision engine; per-resource passwords and permissions enforced in Python core
- CLI: `codelock read` and `codelock check` with real enforcement
- Default unlock session: **Until manually locked** (no auto-lock on IDE restart by default)
- WARN mode: files stay readable; edits require human “Allow once” (AI still blocked)
- Encrypted files open via `codelock://` virtual document after authentication
- Policies tab renamed to **Advanced Rules**; Security tab renamed to **Check**

## 0.5.0

- Protected files block edits immediately (AI changes reverted on typing, not only on save)
- New inline **Protect** wizard on Locks tab with clear permission checkboxes (View, Edit, Create, Delete, Rename)
- One-click presets: AI-safe lock, Edit protection, Full password lock
- Policy cards show which actions are protected
- Context menu protect opens the panel wizard instead of scattered Cursor popups

## 0.4.3

- VS Code Marketplace publisher restored to `codelock` (extension ID: `codelock.codelock`)
- Added `npm run package:vscode` and `npm run package:openvsx` for separate marketplace builds

## 0.4.2

- Default unlock duration is now **Until IDE closes** (no more staying unlocked after restart)
- Unlocking to **open** a file always uses until-close (not 30 minutes)
- All sessions auto-lock when VS Code/Cursor closes (`codelock.lockSessionsOnIdeClose`)
- Sessions cleared on startup so protected files are locked after every reopen
- CodeLock UI loads immediately; engine setup runs in the background (faster open)

## 0.4.1

- Renamed publisher namespace to `codelock-protect` for Open VSX (distinct from CodeClock / CODEDOCK)
- Extension ID is now `codelock-protect.codelock`

## 0.4.0

- Professional CodeLock icon in activity bar (matches brand logo)
- Fixed missing marketplace icon (`codelock-icon.png`)
- Cursor/VS Code sidebar welcome with Open Panel, Retry Engine, and View Logs
- Smarter Python discovery on Windows (`py -0p`, prefers newest 3.11+)
- Auto-upgrades pip and reinstalls engine deps when extension updates
- Clear prompts when Python is too old, with install/path shortcuts

## 0.3.9

- Fix Locks tab showing three password fields when protecting (now two: password + confirm)
- Passwords are per-computer only; no old password required when policy was synced from another machine
- AI and automated agents can no longer bypass protection via Allow/Skip on warn mode
- Stricter AI detection for Cursor Composer and bulk edits
- Protected files block AI edits even when password unlock would apply to humans

## 0.3.8

- Auto-install Python dependencies on first run (fixes `platformdirs` / engine unavailable on new machines)
- Better Python discovery (`py -3`, `python3`, `python`)
- Retry Engine reinstalls dependencies and restarts the engine
- Improved Marketplace keywords and description

## 0.3.7

- Marketplace packaging: include README and bundled Python engine
- Policy integrity UI no longer breaks when policy file is edited externally
- Policy delete uses native confirmation dialog
- Open CodeLock command and Ctrl+Alt+L shortcut

## 0.3.6

- Fix policy integrity error blocking the Locks UI
- Restore trusted policy banner on all tabs

## 0.3.5

- Fix policy edit (frozen rule metadata)
- Fix policy delete confirmation in Cursor webview
- Colour-coded policy groups on Locks tab
