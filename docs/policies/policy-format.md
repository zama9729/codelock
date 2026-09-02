# Policy format

File: `{project}/.codelock/policy.yaml` (safe to commit; no secrets).

Version `1` accepts both the original compact form and the richer form.

Compact (still valid):

```yaml
version: 1
rules:
  - path: src/payroll/**
    mode: password
```

Richer:

```yaml
version: 1
name: Payroll Protection
enabled: true
rules:
  - resources:
      - src/payroll/**
    actions:
      - edit
      - delete
      - rename
    decision: password
    enabled: true
```

`path`/`mode` and `resources`/`decision` are equivalent. If `actions` is omitted, the rule applies to create, edit, delete, and rename (not read).

Disabled rules (`enabled: false`) and a disabled policy (`enabled: false` at the top level) are ignored.

Unsupported versions fail closed. Malformed YAML is not rewritten.
