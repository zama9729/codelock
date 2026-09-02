"""Rule matching, specificity scoring, and glob compilation.

Precedence (deterministic):

1. Only matching rules are considered.
2. The matching rule with the highest specificity score wins.
3. Equal specificity: the later rule in the policy file wins.
4. No match: unprotected (ALLOW).

Specificity:
* Exact file (no glob metacharacters): 1_000_000 + component count
* Directory / recursive glob (``dir/**`` or ``dir/``):
  100_000 + (literal components * 1_000) + literal character length
* Other globs: (literal-prefix components * 1_000) + literal length
  minus wildcard count
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from functools import lru_cache

from codelock.policy.models import ProtectionRule
from codelock.storage.paths import has_glob_metacharacters

ACTION_ALIASES = {
    "modify": "edit",
    "write": "edit",
    "update": "edit",
}


def normalize_action(operation: str) -> str:
    value = str(operation or "edit").strip().lower()
    return ACTION_ALIASES.get(value, value)

_GLOB_SPLIT = re.compile(r"(\*\*|\*|\?)")


def compute_specificity(pattern: str) -> int:
    normalized = pattern.replace("\\", "/").rstrip("/")
    if not has_glob_metacharacters(normalized):
        return 1_000_000 + len([p for p in normalized.split("/") if p])

    literal_prefix = _literal_prefix(normalized)
    prefix_parts = [p for p in literal_prefix.split("/") if p]
    wildcards = sum(normalized.count(ch) for ch in "*?[")
    is_dir_glob = normalized.endswith("/**") or normalized.endswith("/*")
    base = 100_000 if is_dir_glob else 0
    return base + (len(prefix_parts) * 1_000) + len(literal_prefix) - wildcards


def _literal_prefix(pattern: str) -> str:
    parts: list[str] = []
    for part in pattern.split("/"):
        if has_glob_metacharacters(part):
            break
        parts.append(part)
    return "/".join(parts)


@lru_cache(maxsize=2048)
def compile_glob(pattern: str) -> re.Pattern[str]:
    """Compile a POSIX glob (including ``**``) to a full-match regex."""
    normalized = pattern.replace("\\", "/").strip()
    if normalized.endswith("/"):
        normalized = normalized[:-1]
    regex = _glob_to_regex(normalized)
    flags = re.IGNORECASE if os.name == "nt" else 0
    return re.compile(rf"^{regex}$", flags)


def _glob_to_regex(pattern: str) -> str:
    """Translate a glob with ``**`` into a regular expression body."""
    out: list[str] = []
    i = 0
    length = len(pattern)
    while i < length:
        if pattern.startswith("**", i):
            next_slash = i + 2 < length and pattern[i + 2] == "/"
            if out and out[-1] == "/":
                out.pop()
                out.append("(?:/.*)?")
                i += 3 if next_slash else 2
            elif next_slash:
                out.append("(?:.*/)?")
                i += 3
            else:
                out.append(".*")
                i += 2
            continue
        char = pattern[i]
        if char == "*":
            out.append("[^/]*")
        elif char == "?":
            out.append("[^/]")
        elif char == "[":
            end = pattern.find("]", i + 1)
            if end == -1:
                out.append(re.escape(char))
            else:
                out.append(pattern[i : end + 1])
                i = end
        else:
            out.append(re.escape(char))
        i += 1
    return "".join(out)


def pattern_matches(pattern: str, relative_path: str) -> bool:
    path = relative_path.replace("\\", "/")
    normalized = pattern.replace("\\", "/").strip()
    prefix = _literal_prefix(normalized.rstrip("/"))
    if prefix and path != prefix and not path.startswith(prefix + "/"):
        return False
    compiled = compile_glob(pattern)
    if compiled.match(path):
        return True
    # A folder rule without ** still protects descendants when the pattern
    # names a directory prefix with no wildcards.
    if not has_glob_metacharacters(pattern):
        folder = pattern.rstrip("/")
        if path == folder or path.startswith(folder + "/"):
            return True
    return False


@dataclass(frozen=True)
class Match:
    rule: ProtectionRule
    relative_path: str


def matching_rules(
    rules: list[ProtectionRule],
    relative_path: str,
    action: str = "edit",
) -> list[ProtectionRule]:
    wanted = normalize_action(action)
    matches: list[ProtectionRule] = []
    for rule in rules:
        if not rule.enabled:
            continue
        if wanted not in rule.actions:
            continue
        patterns = rule.resources or (rule.path,)
        best = -1
        for pattern in patterns:
            if pattern_matches(pattern, relative_path):
                best = max(best, compute_specificity(pattern))
        if best >= 0:
            if rule.specificity == best:
                matches.append(rule)
            else:
                matches.append(
                    ProtectionRule(
                        path=rule.path,
                        mode=rule.mode,
                        source_index=rule.source_index,
                        specificity=best,
                        resources=rule.resources,
                        actions=rule.actions,
                        enabled=rule.enabled,
                        reason=rule.reason,
                        lock_id=rule.lock_id,
                    )
                )
    return matches


def select_effective_rule(
    rules: list[ProtectionRule],
    relative_path: str,
    action: str = "edit",
) -> ProtectionRule | None:
    matches = matching_rules(rules, relative_path, action)
    if not matches:
        return None
    matches.sort(key=lambda rule: (rule.specificity, rule.source_index))
    return matches[-1]


def invalidate_rule_cache() -> None:
    compile_glob.cache_clear()
