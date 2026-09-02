import * as vscode from "vscode";
import { PROTECTION_DESCRIPTIONS, PROTECTION_LABELS, modeLabel } from "./labels";
import { ProtectionMode } from "./types";
import { promptNewPassword } from "./dialogs";

export interface ProtectChoice {
  mode: ProtectionMode;
  password?: string;
  saveAsPolicy?: boolean;
  policyName?: string;
  policyDescription?: string;
}

const MODES: ProtectionMode[] = ["password", "warn", "block"];

export async function showProtectDialog(options: {
  title: string;
  targetLabel: string;
  allowSaveAsPolicy?: boolean;
  defaultPolicyName?: string;
}): Promise<ProtectChoice | undefined> {
  const picked = await vscode.window.showQuickPick(
    MODES.map((mode) => ({
      label: PROTECTION_LABELS[mode],
      description: PROTECTION_DESCRIPTIONS[mode],
      mode,
    })),
    {
      title: options.title,
      placeHolder: `Choose protection for ${options.targetLabel}`,
      ignoreFocusOut: true,
    }
  );
  if (!picked) {
    return undefined;
  }
  let password: string | undefined;
  if (picked.mode === "password") {
    password = await promptNewPassword();
    if (!password) {
      return undefined;
    }
  }
  let saveAsPolicy = false;
  let policyName = options.defaultPolicyName;
  let policyDescription: string | undefined;
  if (options.allowSaveAsPolicy) {
    const save = await vscode.window.showQuickPick(
      [
        { label: "Protect only", value: false },
        { label: "Save as Policy", value: true },
      ],
      { title: "Save configuration?", placeHolder: "Optional" }
    );
    if (!save) {
      return undefined;
    }
    saveAsPolicy = Boolean(save.value);
    if (saveAsPolicy) {
      policyName = await vscode.window.showInputBox({
        title: "Policy name",
        prompt: "Name this reusable policy",
        value: options.defaultPolicyName || "",
        ignoreFocusOut: true,
        validateInput: (v) => (v.trim() ? undefined : "Policy name is required."),
      });
      if (!policyName?.trim()) {
        return undefined;
      }
      policyDescription = await vscode.window.showInputBox({
        title: "Description (optional)",
        prompt: "What does this policy protect?",
        ignoreFocusOut: true,
      });
    }
  }
  return {
    mode: picked.mode,
    password,
    saveAsPolicy,
    policyName: policyName?.trim(),
    policyDescription: policyDescription?.trim(),
  };
}

export async function confirmRemoveProtection(relativePath: string): Promise<boolean> {
  const choice = await vscode.window.showWarningMessage(
    `Remove protection?\n\n${relativePath}\n\nThis will remove CodeLock protection from this resource.`,
    { modal: true },
    "Remove Protection"
  );
  return choice === "Remove Protection";
}

export async function resolveProtectionConflict(options: {
  path: string;
  currentMode: string;
  currentPolicy?: string;
  newMode: string;
  newPolicy?: string;
}): Promise<"replace" | "keep" | "cancel"> {
  const current = modeLabel(options.currentMode);
  const next = modeLabel(options.newMode);
  const detail = options.currentPolicy
    ? `Current: ${current} (${options.currentPolicy})\nNew: ${next}${options.newPolicy ? ` (${options.newPolicy})` : ""}`
    : `Current: ${current}\nNew: ${next}`;
  const choice = await vscode.window.showWarningMessage(
    `This file already has protection.\n\n${options.path}\n\n${detail}`,
    { modal: true },
    "Replace Existing",
    "Keep Current",
    "Cancel"
  );
  if (choice === "Replace Existing") {
    return "replace";
  }
  if (choice === "Keep Current") {
    return "keep";
  }
  return "cancel";
}

export async function showAlreadyProtected(path: string, policyName?: string): Promise<void> {
  const who = policyName ? ` by ${policyName}` : "";
  await vscode.window.showInformationMessage(
    `Already protected\n\n${path} is already protected${who}.`,
    "Done"
  );
}
