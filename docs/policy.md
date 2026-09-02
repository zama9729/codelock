# Policy

## File

Path: `{project_root}/.codelock/policy.yaml`

This file is configuration only. It must never contain passwords.

Example:

```yaml
version: 1

rules:
  - path: "src/payroll/**"
    mode: password
  - path: "src/auth/**"
    mode: password
  - path: "src/database/migrations/**"
    mode: block
  - path: "src/components/**"
    mode: allow
```

## What to commit

| File | Commit? |
| --- | --- |
| `.codelock/policy.yaml` | Yes — team-visible protection intent |
| Argon2 hashes under the user data directory | No — per-user secrets |
| Engine logs and audit JSONL | Usually no |

## Precedence

Deterministic:

1. Only matching rules are considered.
2. Highest **specificity** wins.
3. Equal specificity: the **later** rule in the file wins.
4. No match: unprotected (`ALLOW`).

Specificity:

- Exact path, no glob: `1_000_000 + component count`
- Directory / recursive glob (`dir/**`): `100_000 + (literal components × 1000) + literal length − wildcards`
- Other globs: `(literal prefix components × 1000) + literal length − wildcards`

So:

```yaml
- path: src/**
  mode: allow
- path: src/payroll/**
  mode: password
```

`src/payroll/SalaryCalculator.ts` → **password**.

`BLOCK` is never bypassed by a temporary unlock.

## Modes

| Mode | Decision |
| --- | --- |
| `allow` | Allow |
| `warn` | Confirmation required |
| `password` | Password / temporary unlock required |
| `block` | Deny |

## Missing vs corrupt

| State | Behavior |
| --- | --- |
| No policy file | Empty rule set, paths are unprotected |
| Corrupt / invalid policy | Fail closed: operations are denied until the file is fixed |

CodeLock never deletes or silently rewrites a broken policy.
