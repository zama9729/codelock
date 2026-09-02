import * as crypto from "crypto";
import * as vscode from "vscode";
import { EngineClient } from "./engineClient";
import { PolicyRule } from "./types";
import { relativeToRoot } from "./workspace";
import { ruleCovers } from "./matching";
import {
  confirmRemoveProtection,
  resolveProtectionConflict,
  showAlreadyProtected,
  showProtectDialog,
} from "./protectionDialog";
import { modeLabel } from "./labels";

export interface NamedPolicy {
  policy_id: string;
  policy_name: string;
  description: string;
  mode: string;
  resources: string[];
  lock_id?: string;
  actions?: string[];
}

export interface ResourceState {
  protected: boolean;
  relative_path: string;
  mode: string;
  unlocked: boolean;
  policy_id?: string;
  policy_name?: string;
  has_local_password?: boolean;
}

export class PolicyService {
  constructor(private readonly engine: EngineClient) {}

  async getResourceState(projectRoot: string, fsPath: string): Promise<ResourceState> {
    return this.engine.call<ResourceState>("resource_state", {
      project_root: projectRoot,
      path: fsPath,
    });
  }

  async listPolicies(projectRoot: string): Promise<NamedPolicy[]> {
    const result = await this.engine.call<{ policies: NamedPolicy[] }>("list_policies", {
      project_root: projectRoot,
    });
    return result.policies || [];
  }

  async protectResources(
    projectRoot: string,
    paths: string[],
    choice: {
      mode: string;
      password?: string;
      policyId?: string;
      policyName?: string;
      description?: string;
      lockId?: string;
      groupName?: string;
      replaceExisting?: boolean;
      actions?: string[];
    }
  ): Promise<void> {
    let lockId = choice.lockId;
    for (const target of paths) {
      const relative = relativeToRoot(projectRoot, target);
      const state = await this.getResourceState(projectRoot, target);
      if (state.protected) {
        if (
          state.policy_id &&
          choice.policyId &&
          state.policy_id === choice.policyId &&
          state.mode === choice.mode
        ) {
          await showAlreadyProtected(relative, state.policy_name);
          continue;
        }
        if (!choice.replaceExisting) {
          const action = await resolveProtectionConflict({
            path: relative,
            currentMode: state.mode,
            currentPolicy: state.policy_name,
            newMode: choice.mode,
            newPolicy: choice.policyName,
          });
          if (action === "cancel" || action === "keep") {
            continue;
          }
        }
        let removalPassword = choice.password;
        if (state.mode === "password" && state.has_local_password && !removalPassword) {
          removalPassword = await vscode.window.showInputBox({
            title: "Replace protection",
            prompt: "Enter your current protection password on this computer.",
            password: true,
            ignoreFocusOut: true,
          });
          if (!removalPassword) {
            continue;
          }
        }
        await this.engine.call("unprotect", {
          project_root: projectRoot,
          path: target,
          password: removalPassword,
          source: "ide",
        });
      }
      const rule = await this.engine.call<PolicyRule>("protect", {
        project_root: projectRoot,
        path: target,
        mode: choice.mode,
        password: choice.password,
        lock_id: lockId || choice.lockId,
        policy_id: choice.policyId,
        policy_name: choice.policyName,
        group_name: choice.groupName,
        description: choice.description,
        actions: choice.actions,
        source: "ide",
      });
      lockId = rule.lock_id || lockId;
    }
  }

  async protectWithDialog(projectRoot: string, uris: vscode.Uri[], options?: { folder?: boolean }): Promise<void> {
    const paths = uris.map((u) => u.fsPath);
    const label = options?.folder
      ? paths[0].split(/[/\\]/).pop() + "/"
      : paths.length === 1
        ? paths[0].split(/[/\\]/).pop() || paths[0]
        : `${paths.length} files`;
    const title = options?.folder
      ? "Protect Folder"
      : paths.length === 1
        ? "Protect File"
        : `Protect ${paths.length} files`;
    const choice = await showProtectDialog({
      title,
      targetLabel: label,
      allowSaveAsPolicy: true,
      defaultPolicyName: options?.folder ? `${label.replace(/\/$/, "")} Protection` : undefined,
    });
    if (!choice) {
      return;
    }
    const policyId = choice.saveAsPolicy ? crypto.randomBytes(8).toString("hex") : undefined;
    await this.protectResources(projectRoot, paths, {
      mode: choice.mode,
      password: choice.password,
      policyId,
      policyName: choice.saveAsPolicy ? choice.policyName : undefined,
      description: choice.policyDescription,
      replaceExisting: true,
    });
    void vscode.window.showInformationMessage(
      choice.saveAsPolicy
        ? `Policy "${choice.policyName}" created and applied.`
        : "Protection applied."
    );
  }

  async removeProtection(projectRoot: string, uri: vscode.Uri): Promise<void> {
    const relative = relativeToRoot(projectRoot, uri.fsPath);
    const state = await this.getResourceState(projectRoot, uri.fsPath);
    if (!state.protected) {
      void vscode.window.showInformationMessage(`${relative} is not protected.`);
      return;
    }
    if (!(await confirmRemoveProtection(relative))) {
      return;
    }
    let password: string | undefined;
    if (state.mode === "password" && state.has_local_password) {
      password = await vscode.window.showInputBox({
        title: "Remove Protection",
        prompt: "Enter your protection password on this computer.",
        password: true,
        ignoreFocusOut: true,
      });
      if (!password) {
        return;
      }
    }
    await this.engine.call("unprotect", {
      project_root: projectRoot,
      path: uri.fsPath,
      password,
      source: "ide",
    });
    void vscode.window.showInformationMessage("Protection removed.");
  }

  ruleAppliesToPath(rule: PolicyRule, relative: string): boolean {
    return ruleCovers(rule, relative);
  }

  formatPolicyCard(policy: NamedPolicy, rules: PolicyRule[]): { fileCount: number } {
    let count = 0;
    for (const rule of rules) {
      if (policy.policy_id && rule.policy_id === policy.policy_id) {
        count += rule.resources?.length || 1;
      }
    }
    if (!count) {
      count = policy.resources.length;
    }
    return { fileCount: count };
  }
}
