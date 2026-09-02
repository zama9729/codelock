# Threat model (MVP)

## In scope

- Accidental AI/agent edits through the host IDE
- Accidental human edits of marked files (when the host cannot tell them apart)
- Casual inspection of the policy file (it contains no secrets)
- Local password guessing (Argon2id + backoff)

## Out of scope for this MVP

- Malware or another process writing files directly
- A user with Administrator/root rewriting hashes or policy
- A compromised VS Code/Cursor extension host
- Network attackers (there is no network service)
- Recovery of a forgotten password (hashes cannot be reversed)

## Honest guarantees

CodeLock can refuse IDE-observed operations and record an audit trail.

It cannot guarantee that a file on disk is unmodified by every process on the machine.
