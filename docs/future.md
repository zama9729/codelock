# Future architecture

This MVP stops at a local engine plus an IDE adapter. The intended evolution is:

```text
IDE Extension
      │
      ▼
Local Protection Engine
      │
      ▼
OS-level enforcement
      │
      ▼
AI Agent Gateway
      │
      ▼
Optional Team Policy Server
```

Possible later work (not implemented):

- Filesystem minifilter / FSEvents / inotify daemon
- Agent gateway for Cursor, VS Code, Claude Code, Codex, Copilot, JetBrains, Windsurf, Cline
- Enterprise policy distribution and central audit
- Role-based approvals

The engine already keeps policy, secrets, and sessions separate so an OS daemon can call the same `ProtectionManager`.
