# Testing

```bash
python -m pip install -e ".[dev]"
python -m pytest
python -m pytest tests/unit tests/integration tests/e2e tests/security tests/performance
cd extension && npm run lint && npm run package
```

Tests cover policy parsing (legacy and rich), precedence, passwords, sessions, audit, IPC, CLI, path security, concurrency, offline operation, reset, and evaluation performance up to 10,000 rules.

Symlink tests skip on Windows accounts that cannot create symlinks.
