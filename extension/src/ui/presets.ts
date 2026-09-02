import { PolicyRule, ProtectionMode } from "../types";

export interface Preset {
  id: string;
  title: string;
  summary: string;
  needsPassword: boolean;
}

export const PRESETS: Preset[] = [
  {
    id: "password",
    title: "Password protect",
    summary: "AI and IDE must enter your password to open or edit these paths.",
    needsPassword: true,
  },
  {
    id: "warn",
    title: "Warn before edit",
    summary: "Show a confirmation before changes. Good for files you want visible but protected.",
    needsPassword: false,
  },
  {
    id: "block",
    title: "Hard block",
    summary: "No edits at all — even AI cannot change these files.",
    needsPassword: false,
  },
  {
    id: "secrets",
    title: "Protect secrets",
    summary: "Password-lock .env, keys, and credential files from AI edits.",
    needsPassword: true,
  },
  {
    id: "source",
    title: "Protect source code",
    summary: "Password-lock everything under src/ — AI needs your password to touch it.",
    needsPassword: true,
  },
];

const SECRET_PATHS = [".env", ".env.*", "**/*.pem", "**/*.key", "**/secrets/**", "**/*credential*"];

export function policyFromPreset(
  id: string,
  selectedPaths: string[],
  current: { name?: string; enabled?: boolean; rules: PolicyRule[] }
): Record<string, unknown> {
  const incoming = rulesForPreset(id, selectedPaths);
  const incomingKeys = new Set(incoming.flatMap((rule) => rule.resources || [rule.path]));
  const kept = current.rules.filter((rule) => {
    const keys = rule.resources?.length ? rule.resources : [rule.path];
    return !keys.some((key) => incomingKeys.has(key));
  });
  return {
    version: 1,
    name: current.name || "CodeLock",
    enabled: current.enabled !== false,
    rules: [...kept, ...incoming],
  };
}

function rulesForPreset(id: string, selectedPaths: string[]): PolicyRule[] {
  if (id === "secrets") {
    return [rule(SECRET_PATHS, "password", ["read", "create", "edit", "delete", "rename"])];
  }
  if (id === "source") {
    return [rule(["src/**"], "password", ["read", "create", "edit", "delete", "rename"])];
  }
  const paths = selectedPaths.map(folderGlob).filter(Boolean);
  if (!paths.length) {
    throw new Error("Select a file or folder first, then choose a ready-made policy.");
  }
  if (id === "password") {
    return [rule(paths, "password", ["read", "create", "edit", "delete", "rename"])];
  }
  if (id === "warn") {
    return [rule(paths, "warn", ["create", "edit", "delete", "rename"])];
  }
  if (id === "block") {
    return [rule(paths, "block", ["create", "edit", "delete", "rename"])];
  }
  if (id === "allow") {
    return [rule(paths, "allow", ["read", "create", "edit", "delete", "rename"])];
  }
  throw new Error("Unknown policy.");
}

function folderGlob(path: string): string {
  const value = path.replace(/\\/g, "/").replace(/\/$/, "");
  return value;
}

function rule(resources: string[], mode: ProtectionMode, actions: string[]): PolicyRule {
  return {
    path: resources[0],
    mode,
    decision: mode,
    resources,
    actions,
    enabled: true,
  };
}
