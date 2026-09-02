# Privacy

CodeLock is offline-first. Core protection does not require the internet.

## What is stored locally

| Data | Where | Leaves the machine? |
| --- | --- | --- |
| Policy YAML (paths, modes, no secrets) | `{project}/.codelock/policy.yaml` | Only if you commit or copy it |
| Argon2id password hashes | OS application-data directory | No |
| Audit events (path, action, decision) | OS application-data directory | No |
| Engine logs | stderr / IDE output channel | No |

## What is processed

File paths relative to the project, policy rules, and password verification. File **contents** are not sent anywhere. The engine does not read source to make a decision; it matches paths.

## What is transmitted

**Nothing by default.** There is no account, telemetry, crash reporter, or remote audit.

The IDE extension talks to the local Python engine over **child-process stdio**. That is not a network socket.

## What is never collected

Source code, file contents, passwords, hashes, tokens, API keys, Git credentials, clipboard, AI prompts, or AI responses.

## Internet

Not required for lock, unlock, evaluate, audit, CLI, or the extension.

Python package install and VS Code Marketplace install use the network. The running product does not.

## Telemetry

CodeLock does not add Sentry, PostHog, Segment, Mixpanel, Google Analytics, or Amplitude.

VS Code / Cursor may collect their own product telemetry. That is outside this repository.
