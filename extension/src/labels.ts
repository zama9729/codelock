import { ProtectionMode } from "./types";

export const PROTECTION_LABELS: Record<ProtectionMode, string> = {
  password: "Password required",
  warn: "Ask before changes",
  block: "Block changes",
  allow: "Allow",
};

export const PROTECTION_DESCRIPTIONS: Record<ProtectionMode, string> = {
  password: "Requires your password for the selected actions.",
  warn: "Shows a warning when a protected action is attempted.",
  block: "Protected actions are denied. AI agents cannot bypass this.",
  allow: "Explicitly allows the selected actions.",
};

export const ACTION_LABELS: Record<string, string> = {
  read: "View",
  edit: "Edit",
  create: "Create",
  delete: "Delete",
  rename: "Rename",
};

export const ALL_ACTION_KEYS = ["read", "edit", "create", "delete", "rename"] as const;

export const PROTECTION_PRESETS = [
  {
    id: "ai-safe",
    label: "AI-safe lock",
    description: "Block view and all changes. Best for secrets and critical files.",
    mode: "block" as ProtectionMode,
    actions: ["read", "edit", "create", "delete", "rename"],
  },
  {
    id: "edit-lock",
    label: "Edit protection",
    description: "Password to save or change files. Viewing is allowed.",
    mode: "password" as ProtectionMode,
    actions: ["edit", "create", "delete", "rename"],
  },
  {
    id: "full-password",
    label: "Full password lock",
    description: "Password required to view and change.",
    mode: "password" as ProtectionMode,
    actions: ["read", "edit", "create", "delete", "rename"],
  },
] as const;

export function modeLabel(mode: string): string {
  return PROTECTION_LABELS[mode as ProtectionMode] || mode.toUpperCase();
}

export function actionLabel(action: string): string {
  return ACTION_LABELS[action] || action;
}

export function formatActionsSummary(actions?: string[]): string {
  const set = new Set(actions || []);
  return ALL_ACTION_KEYS.map((key) => {
    const on = set.has(key);
    return `${on ? "●" : "○"} ${actionLabel(key)}`;
  }).join("  ");
}

export function actionsFromPermissions(perms: {
  view?: boolean;
  edit?: boolean;
  create?: boolean;
  delete?: boolean;
  rename?: boolean;
}): string[] {
  const out: string[] = [];
  if (perms.view) {
    out.push("read");
  }
  if (perms.edit) {
    out.push("edit");
  }
  if (perms.create) {
    out.push("create");
  }
  if (perms.delete) {
    out.push("delete");
  }
  if (perms.rename) {
    out.push("rename");
  }
  return out;
}
