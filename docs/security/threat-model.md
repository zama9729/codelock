# Threat model

## In scope

Accidental IDE and agent edits of marked files, local password guessing, inspection of committed policy YAML.

## Out of scope

Root/admin, malware, other editors, direct filesystem writes outside the IDE adapter, a compromised extension host, network attackers (there is no network service).

## Guarantees

CodeLock can refuse IDE-observed operations and record an audit trail. It cannot guarantee that every process on the machine is unable to change a file unless a future OS-level daemon is added.
