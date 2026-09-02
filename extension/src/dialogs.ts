import * as vscode from "vscode";
import { EvaluationResult, EngineUnavailableError } from "./types";

export async function showEngineUnavailable(): Promise<"retry" | "logs" | undefined> {
  const choice = await vscode.window.showErrorMessage(
    "CodeLock engine unavailable.\n\nProtected operations are denied until the local engine is running again.",
    "Retry",
    "View Logs"
  );
  if (choice === "Retry") {
    return "retry";
  }
  if (choice === "View Logs") {
    return "logs";
  }
  return undefined;
}

export async function confirmWarn(relativePath: string): Promise<boolean> {
  const choice = await vscode.window.showWarningMessage(
    `Protected File\n\nThe following protected resource is being modified:\n\n${relativePath}`,
    { modal: true },
    "Allow"
  );
  return choice === "Allow";
}

export async function showBlocked(relativePath: string, mode: string, explanation?: string): Promise<void> {
  const body = explanation?.trim()
    ? explanation
    : `Modification is blocked by CodeLock policy.\n\nFile:\n${relativePath}\n\nProtection:\n${mode.toUpperCase()}`;
  await vscode.window.showErrorMessage(`Protected File\n\n${body}`, { modal: true });
}

export async function promptUnlock(): Promise<{ password: string; duration: string } | undefined> {
  const duration = await vscode.window.showQuickPick(
    [
      { label: "Unlock once", description: "Authorize one protected operation", duration: "once" },
      { label: "Unlock for 5 minutes", duration: "5m" },
      { label: "Unlock for 15 minutes", duration: "15m" },
      { label: "Unlock for 30 minutes", description: "Persists across IDE restart", duration: "30m" },
      { label: "Unlock for 1 hour", duration: "1h" },
      { label: "Unlock for 4 hours", description: "Persists across IDE restart", duration: "4h" },
      { label: "Unlock until IDE closes", duration: "until_close" },
    ],
    { title: "CodeLock authorization", placeHolder: "How long should this unlock last?" }
  );
  if (!duration) {
    return undefined;
  }
  const password = await vscode.window.showInputBox({
    title: "Protected File",
    prompt: "This resource requires authorization before modification.",
    password: true,
    ignoreFocusOut: true,
  });
  if (password === undefined) {
    return undefined;
  }
  return { password, duration: duration.duration };
}

export async function promptNewPassword(): Promise<string | undefined> {
  const first = await vscode.window.showInputBox({
    title: "Set your protection password",
    prompt: "Choose a password for this computer. It is stored locally and never written to the project.",
    password: true,
    ignoreFocusOut: true,
    validateInput: (value) => (value ? undefined : "Password must not be empty."),
  });
  if (first === undefined) {
    return undefined;
  }
  const second = await vscode.window.showInputBox({
    title: "Confirm your protection password",
    password: true,
    ignoreFocusOut: true,
  });
  if (second === undefined) {
    return undefined;
  }
  if (first !== second) {
    void vscode.window.showErrorMessage("Passwords do not match.");
    return undefined;
  }
  return first;
}

export async function pickMode(): Promise<string | undefined> {
  const picked = await vscode.window.showQuickPick(
    [
      { label: "Password", description: "Require authorization", mode: "password" },
      { label: "Warn", description: "Ask before modifying", mode: "warn" },
      { label: "Block", description: "Deny all modifications", mode: "block" },
      { label: "Allow", description: "Explicitly allow", mode: "allow" },
    ],
    { title: "Protection mode" }
  );
  return picked?.mode;
}

export function formatEvaluation(result: EvaluationResult): string {
  return `${result.decision.toUpperCase()} — ${result.reason}`;
}

export function isUnavailable(error: unknown): error is EngineUnavailableError {
  return error instanceof EngineUnavailableError;
}
