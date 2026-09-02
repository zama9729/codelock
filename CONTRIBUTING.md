# Contributing

Install:

```bash
python -m pip install -e ".[dev]"
cd extension && npm install && npm run compile
```

Run:

```bash
python -m pytest
npm --prefix extension run lint
```

Rules:

- The Python engine in `core/codelock` is the only decision-maker.
- Do not add network calls, telemetry, or accounts to core flows.
- Do not store passwords in YAML, JSON policy, logs, or audit.
- Unknown security inputs fail closed.
- Keep files under 500 lines.
- Add a regression test with every bug fix.

Security reports: see [SECURITY.md](SECURITY.md).
