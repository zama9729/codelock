import * as vscode from "vscode";

export const UNLOCK_DURATIONS = [
  { value: "manual", label: "Until manually locked (recommended)" },
  { value: "until_close", label: "Until IDE closes" },
  { value: "once", label: "One operation only" },
  { value: "5m", label: "5 minutes" },
  { value: "15m", label: "15 minutes" },
  { value: "30m", label: "30 minutes (persists across restart)" },
  { value: "1h", label: "1 hour" },
  { value: "4h", label: "4 hours (persists across restart)" },
] as const;

export type UnlockDurationValue = (typeof UNLOCK_DURATIONS)[number]["value"];

const DEFAULT = "manual";

export function getDefaultUnlockDuration(): UnlockDurationValue {
  const value = vscode.workspace.getConfiguration("codelock").get<string>("defaultUnlockDuration", DEFAULT);
  const allowed = new Set(UNLOCK_DURATIONS.map((d) => d.value));
  return (allowed.has(value as UnlockDurationValue) ? value : DEFAULT) as UnlockDurationValue;
}

export async function setDefaultUnlockDuration(value: string): Promise<void> {
  await vscode.workspace.getConfiguration("codelock").update("defaultUnlockDuration", value, true);
}

export function durationLabel(value: string): string {
  return UNLOCK_DURATIONS.find((d) => d.value === value)?.label || value;
}
