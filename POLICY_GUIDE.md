# Policy guide

See [docs/policy.md](docs/policy.md) and [docs/policies/policy-format.md](docs/policies/policy-format.md).

Example policies (copy into `{project}/.codelock/policy.yaml` — they are **not** auto-enabled):

- [docs/examples/default-development.yaml](docs/examples/default-development.yaml)
- [docs/examples/authentication-protection.yaml](docs/examples/authentication-protection.yaml)
- [docs/examples/database-protection.yaml](docs/examples/database-protection.yaml)
- [docs/examples/secrets-protection.yaml](docs/examples/secrets-protection.yaml)

Policy files must not contain passwords. Unknown versions and corrupt YAML fail closed.
