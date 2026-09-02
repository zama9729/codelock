# Architecture

See [docs/architecture.md](docs/architecture.md) for the full architecture overview.

Summary:

```text
IDE / CLI adapter
       ↓
Local JSON-RPC (stdio)
       ↓
Python ProtectionManager (source of truth)
       ↓
Policy · Authorization · Audit · Local storage
```

The extension and CLI never implement their own policy logic.
