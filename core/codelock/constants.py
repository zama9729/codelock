"""Shared constants. No secrets live here."""

from __future__ import annotations

APP_NAME = "CodeLock"
APP_AUTHOR = "CodeLock"

POLICY_DIR_NAME = ".codelock"
POLICY_FILENAME = "policy.yaml"
SUPPORTED_POLICY_VERSIONS = frozenset({1})
CURRENT_POLICY_VERSION = 1

# Argon2id parameters: memory-hard, offline-safe defaults.
# time_cost=3, memory_cost=64 MiB, parallelism=2.
ARGON2_TIME_COST = 3
ARGON2_MEMORY_COST_KIB = 65536
ARGON2_PARALLELISM = 2
ARGON2_HASH_LEN = 32
ARGON2_SALT_LEN = 16

# Reject empty and oversized passwords. 4096 UTF-8 bytes is well above
# any legitimate passphrase and prevents resource exhaustion.
PASSWORD_MIN_LENGTH = 1
PASSWORD_MAX_BYTES = 4096

# Failed-attempt backoff (monotonic seconds). Not a lockout.
AUTH_FAILURE_DELAYS = (0.0, 0.15, 0.3, 0.6, 1.2, 2.0)
AUTH_FAILURE_MAX_DELAY = 2.0

UNLOCK_DURATIONS = frozenset({"once", "5m", "15m", "30m", "1h", "4h", "until_close", "manual"})
UNLOCK_DURATION_SECONDS = {
    "5m": 5 * 60,
    "15m": 15 * 60,
    "30m": 30 * 60,
    "1h": 60 * 60,
    "4h": 4 * 60 * 60,
}

OPERATIONS = frozenset(
    {
        "READ",
        "CREATE",
        "EDIT",
        "MODIFY",
        "DELETE",
        "RENAME",
        "PROTECT",
        "UNPROTECT",
        "LOCK",
        "UNLOCK",
        "SET_PASSWORD",
        "VALIDATE",
        "SIMULATE",
    }
)

# File operations that may be evaluated against policy. Other OPERATIONS
# values are audit/control verbs and must not be treated as file actions.
FILE_OPERATIONS = frozenset({"READ", "CREATE", "EDIT", "MODIFY", "DELETE", "RENAME"})
PROTECTED_ACTIONS = ("create", "edit", "delete", "rename")
ALL_ACTIONS = ("read", "create", "edit", "delete", "rename")

SOURCES = frozenset({"ide", "cli", "engine", "unknown", "human", "ai", "terminal", "git", "external"})

PROVENANCE_SOURCES = frozenset({"human", "ai", "terminal", "git", "external", "unknown"})

IPC_PROTOCOL = "codelock-jsonrpc-1"
JSONRPC_VERSION = "2.0"

# Environment override used by tests. Never required in production.
DATA_DIR_ENV = "CODELOCK_DATA_DIR"

DEFAULT_AUDIT_LIMIT = 200
MAX_AUDIT_LIMIT = 5000

# Reject oversized IPC frames (DoS). Paths and policy payloads fit well below this.
MAX_IPC_BYTES = 1_048_576
