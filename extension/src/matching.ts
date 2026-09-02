import { PolicyRule } from "./types";

export function ruleCovers(rule: PolicyRule, relative: string): boolean {
  const patterns = rule.resources?.length ? rule.resources : [rule.path];
  return patterns.some((pattern) => patternCovers(pattern, relative));
}

export function patternCovers(pattern: string, relative: string): boolean {
  const path = relative.replace(/\\/g, "/");
  const raw = (pattern || "").replace(/\\/g, "/").trim();
  if (!raw) {
    return false;
  }
  if (raw === "**" || raw === "**/*") {
    return true;
  }
  const prefix = raw.replace(/\/\*\*$/, "").replace(/\/\*$/, "").replace(/\/$/, "");
  if (path === raw || path === prefix) {
    return true;
  }
  return Boolean(prefix) && path.startsWith(`${prefix}/`);
}

export function isDirectRule(rule: PolicyRule, relative: string): boolean {
  const patterns = rule.resources?.length ? rule.resources : [rule.path];
  const path = relative.replace(/\\/g, "/");
  return patterns.some((pattern) => {
    const raw = (pattern || "").replace(/\\/g, "/").trim();
    const prefix = raw.replace(/\/\*\*$/, "").replace(/\/\*$/, "").replace(/\/$/, "");
    return path === raw || path === prefix;
  });
}

export function coveringRule(rules: PolicyRule[], relative: string): PolicyRule | undefined {
  const matches = rules.filter((rule) => rule.enabled !== false && rule.mode !== "allow" && ruleCovers(rule, relative));
  return matches.find((rule) => isDirectRule(rule, relative)) ?? matches[0];
}
