import * as crypto from "crypto";
import * as path from "path";
import * as vscode from "vscode";
import { EngineClient } from "../engineClient";
import { PolicyService } from "../policyService";
import { showProtectDialog } from "../protectionDialog";
import { AuditEvent, EvaluationResult, PolicyRule, ProjectStatus, SecurityStatus } from "../types";
import { requireRoot, relativeToRoot } from "../workspace";
import { indexWorkspace } from "../workspaceIndex";
import { getDefaultUnlockDuration, setDefaultUnlockDuration } from "../unlockDuration";
import { policyFromPreset } from "./presets";
import { renderStudio } from "./studioView";

type PanelMessage = {
  type: string;
  path?: string;
  paths?: string[];
  password?: string;
  confirm?: string;
  action?: string;
  mode?: string;
  actions?: string[];
  preset?: string;
  groupName?: string;
  lockId?: string;
  template?: string;
  policyId?: string;
  policyIdx?: number;
  policyName?: string;
  description?: string;
  recoveryKey?: string;
  newPassword?: string;
  duration?: string;
  regenerate?: boolean;
};

export class SetupPanel {
  private panel: vscode.WebviewPanel | undefined;
  private openTab = "locks";
  private pendingWizardPaths: string[] | undefined;

  constructor(
    private readonly engine: EngineClient,
    private readonly extensionUri: vscode.Uri,
    private readonly policies: PolicyService,
    private readonly onChanged: () => Promise<void>
  ) {}

  async showProtectWizard(paths: string[]): Promise<void> {
    this.pendingWizardPaths = paths;
    await this.show("locks");
  }

  async show(tab = "locks"): Promise<void> {
    this.openTab = tab;
    if (this.panel) {
      this.panel.reveal(vscode.ViewColumn.Active);
      await this.refresh();
      return;
    }
    this.panel = vscode.window.createWebviewPanel(
      "codelock.setup",
      "CodeLock",
      vscode.ViewColumn.Active,
      { enableScripts: true, retainContextWhenHidden: true, enableFindWidget: true }
    );
    this.panel.iconPath = vscode.Uri.joinPath(this.extensionUri, "media", "codelock-icon.png");
    this.panel.onDidDispose(() => {
      this.panel = undefined;
    });
    this.panel.webview.onDidReceiveMessage((message) => {
      void this.onMessage(message as PanelMessage);
    });
    await this.refresh();
  }

  async refreshIfOpen(): Promise<void> {
    await this.refresh();
  }

  dispose(): void {
    this.panel?.dispose();
  }

  private async refresh(): Promise<void> {
    if (!this.panel) {
      return;
    }
    try {
      const root = requireRoot();
      const status = await this.engine.call<ProjectStatus>("status", { project_root: root });
      const vault = await this.engine.call<{ configured: boolean }>("vault_status", { project_root: root });
      const policyList = await this.policies.listPolicies(root);
      let groupsResult: { groups: Array<{ lock_id: string; name: string }> } = { groups: [] };
      try {
        groupsResult = await this.engine.call<{ groups: Array<{ lock_id: string; name: string }> }>(
          "list_password_groups",
          { project_root: root }
        );
      } catch {
        // Older bundled engines may not expose list_password_groups yet.
      }
      let security = await this.engine.call<SecurityStatus>("security_status", { project_root: root });
      if (!security.policy_integrity_verified) {
        try {
          await this.engine.call("restore_policy_integrity", { project_root: root, source: "ide" });
          security = await this.engine.call<SecurityStatus>("security_status", { project_root: root });
        } catch {
          // User can restore manually from Settings.
        }
      }
      const tree = await indexWorkspace(status.rules);
      const logoUri = this.panel.webview.asWebviewUri(
        vscode.Uri.joinPath(this.extensionUri, "media", "codelock-icon.png")
      );
      this.panel.webview.html = renderStudio(status, tree, {
        logoUri: logoUri.toString(),
        cspSource: this.panel.webview.cspSource,
        vaultConfigured: vault.configured,
        policies: policyList,
        passwordGroups: groupsResult.groups || [],
        protectedCount: status.protected_count,
        initialTab: this.openTab,
        security,
        defaultUnlockDuration: getDefaultUnlockDuration(),
      });
      if (this.pendingWizardPaths?.length) {
        const paths = this.pendingWizardPaths;
        this.pendingWizardPaths = undefined;
        this.post({
          type: "openProtectWizard",
          paths,
          groups: groupsResult.groups || [],
        });
      } else {
        this.post({ type: "passwordGroups", groups: groupsResult.groups || [] });
      }
    } catch (error) {
      this.panel.webview.html = renderStudio(emptyStatus(), [], {
        logoUri: "",
        cspSource: this.panel.webview.cspSource,
        vaultConfigured: false,
        policies: [],
        passwordGroups: [],
        protectedCount: 0,
        initialTab: this.openTab,
        security: emptySecurity(),
        defaultUnlockDuration: "manual",
      });
      this.post({
        type: "status",
        ok: false,
        text: error instanceof Error ? error.message : "Open a folder to use CodeLock.",
      });
    }
  }

  private async onMessage(message: PanelMessage): Promise<void> {
    const root = requireRoot();
    try {
      if (message.type === "protectApply" && message.paths?.length && message.mode) {
        const targets = toAbsolutePaths(root, message.paths);
        if (!targets.length) {
          this.post({ type: "status", ok: false, text: "No files selected." });
          return;
        }
        if (message.mode === "password" && !message.password) {
          this.post({ type: "status", ok: false, text: "Password is required." });
          return;
        }
        const policyId = message.policyName ? crypto.randomBytes(8).toString("hex") : undefined;
        await this.policies.protectResources(root, targets, {
          mode: message.mode,
          password: message.password,
          actions: message.actions,
          policyId,
          policyName: message.policyName,
          groupName: message.groupName,
          lockId: message.lockId,
          description: message.description,
          replaceExisting: true,
        });
        await this.onChanged();
        await this.refresh();
        this.post({
          type: "status",
          ok: true,
          text: `Protected ${targets.length} item${targets.length === 1 ? "" : "s"}.`,
        });
        return;
      }
      if (message.type === "refresh") {
        await this.refresh();
        return;
      }
      if (message.type === "unlockSelected" && message.paths?.length) {
        const targets = toAbsolutePaths(root, message.paths);
        const password = await vscode.window.showInputBox({
          title: "CodeLock authorization required",
          prompt: "Enter password to unlock selected resources for this session.",
          password: true,
          ignoreFocusOut: true,
        });
        if (!password) {
          return;
        }
        for (const target of targets) {
          await this.engine.call("unlock", {
            project_root: root,
            path: target,
            password,
            duration: getDefaultUnlockDuration(),
            source: "ide",
          });
        }
        await this.onChanged();
        await this.refresh();
        this.post({ type: "status", ok: true, text: "Resources unlocked for this session." });
        return;
      }
      if (message.type === "createPolicy") {
        await this.createPolicyFlow(root);
        return;
      }
      if (message.type === "useTemplate" && message.template) {
        await this.createPolicyFlow(root, message.template);
        return;
      }
      if (message.type === "useTemplate") {
        this.post({ type: "status", ok: false, text: "Template not specified." });
        return;
      }
      if (message.type === "applyPolicy") {
        const policyId = await this.resolvePolicyId(root, message);
        if (!policyId) {
          return;
        }
        await this.applyPolicyFlow(root, policyId);
        return;
      }
      if (message.type === "applyPolicyToSelection" && message.paths?.length) {
        const policyId = await this.resolvePolicyId(root, message);
        if (!policyId) {
          return;
        }
        await this.applyPolicyToPaths(root, policyId, message.paths);
        return;
      }
      if (message.type === "editPolicy") {
        const policyId = await this.resolvePolicyId(root, message);
        if (!policyId) {
          return;
        }
        await this.editPolicyFlow(root, policyId);
        return;
      }
      if (message.type === "deletePolicy") {
        await this.deletePolicyFlow(root, message);
        return;
      }
      if (message.type === "lock") {
        if (!message.password) {
          this.post({ type: "status", ok: false, text: "Password is required." });
          return;
        }
        const relative =
          message.paths?.length ? message.paths : message.path ? [message.path] : [];
        const targets = toAbsolutePaths(root, relative);
        if (!targets.length) {
          this.post({ type: "status", ok: false, text: "No files selected." });
          return;
        }
        await this.policies.protectResources(root, targets, {
          mode: "password",
          password: message.password,
          replaceExisting: true,
        });
        await this.onChanged();
        await this.refresh();
        this.post({
          type: "status",
          ok: true,
          text: `Protected ${targets.length} item${targets.length === 1 ? "" : "s"}.`,
        });
        return;
      }
      if (message.type === "unlock" && message.path && message.password) {
        await this.engine.call("unlock", {
          project_root: root,
          path: resolveTreePath(root, message.path),
          password: message.password,
          duration: "until_close",
          source: "ide",
        });
        await this.onChanged();
        await this.refresh();
        this.post({ type: "status", ok: true, text: "Unlocked." });
        return;
      }
      if (message.type === "relock" && message.path) {
        await this.engine.call("lock", {
          project_root: root,
          path: resolveTreePath(root, message.path),
          source: "ide",
        });
        await this.onChanged();
        await this.refresh();
        return;
      }
      if (message.type === "unprotect" && message.password) {
        const targets = toAbsolutePaths(
          root,
          message.paths?.length ? message.paths : message.path ? [message.path] : []
        );
        for (const target of targets) {
          await this.engine.call("unprotect", {
            project_root: root,
            path: target,
            password: message.password,
            source: "ide",
          });
        }
        await this.onChanged();
        await this.refresh();
        this.post({ type: "status", ok: true, text: "Protection removed." });
        return;
      }
      if (message.type === "addRule") {
        await this.engine.call("protect", {
          project_root: root,
          path: message.path || "",
          mode: message.mode || "password",
          password: message.password,
          source: "ide",
        });
        await this.onChanged();
        await this.refresh();
        this.post({ type: "status", ok: true, text: "Advanced rule added." });
        return;
      }
      if (message.type === "simulate" && message.path) {
        const result = await this.engine.call<EvaluationResult>("simulate", {
          project_root: root,
          path: message.path,
          action: message.action || "edit",
        });
        this.post({ type: "simulateResult", text: result.explanation || result.reason });
        return;
      }
      if (message.type === "auditQuery") {
        const result = await this.engine.call<{ events: AuditEvent[] }>("audit", {
          project_root: root,
          limit: 80,
        });
        this.post({ type: "auditResult", events: result.events });
        return;
      }
      if (message.type === "securityGenerateRecovery") {
        if (message.regenerate) {
          const current = await vscode.window.showInputBox({
            title: "Regenerate recovery key",
            prompt: "Enter your current password to continue.",
            password: true,
            ignoreFocusOut: true,
          });
          if (!current) {
            return;
          }
          try {
            await this.engine.call("verify_password", { project_root: root, password: current });
          } catch {
            this.post({ type: "status", ok: false, text: "Current password is incorrect." });
            return;
          }
        }
        const generated = await this.engine.call<{ recovery_key: string }>("recovery_generate", {});
        this.post({ type: "recoveryKey", key: generated.recovery_key });
        return;
      }
      if (message.type === "securityConfirmRecovery" && message.recoveryKey) {
        await this.engine.call("recovery_setup", {
          project_root: root,
          recovery_key: message.recoveryKey,
          source: "ide",
        });
        await this.refresh();
        this.post({ type: "status", ok: true, text: "Recovery key configured." });
        return;
      }
      if (message.type === "securityCopyRecovery" && message.recoveryKey) {
        await vscode.env.clipboard.writeText(message.recoveryKey);
        this.post({ type: "status", ok: true, text: "Recovery key copied to clipboard." });
        return;
      }
      if (message.type === "securitySaveRecovery" && message.recoveryKey) {
        const uri = await vscode.window.showSaveDialog({
          defaultUri: vscode.Uri.file(path.join(root, "codelock-recovery.key")),
          filters: { "CodeLock Recovery": ["key", "txt"] },
          title: "Save recovery key",
        });
        if (uri) {
          await vscode.workspace.fs.writeFile(uri, Buffer.from(
            `CodeLock Recovery Key\n\nStore this file offline. Do not commit to git.\n\n${message.recoveryKey}\n`,
            "utf8"
          ));
          this.post({ type: "status", ok: true, text: "Recovery file saved." });
        }
        return;
      }
      if (message.type === "securityChangePassword") {
        if (!message.password || !message.newPassword || message.newPassword !== message.confirm) {
          this.post({ type: "status", ok: false, text: "Enter current password and matching new passwords." });
          return;
        }
        await this.engine.call("change_password", {
          project_root: root,
          current_password: message.password,
          new_password: message.newPassword,
          source: "ide",
        });
        this.post({ type: "status", ok: true, text: "Password changed." });
        return;
      }
      if (message.type === "securityRecover") {
        if (!message.recoveryKey?.trim() || !message.newPassword || message.newPassword !== message.confirm) {
          this.post({ type: "status", ok: false, text: "Enter recovery key and matching new passwords." });
          return;
        }
        await this.engine.call("recovery_reset_passwords", {
          project_root: root,
          recovery_key: message.recoveryKey.trim(),
          new_password: message.newPassword,
          source: "ide",
        });
        await this.onChanged();
        await this.refresh();
        this.post({ type: "status", ok: true, text: "Password reset using recovery key." });
        return;
      }
      if (message.type === "securityLockAll") {
        await this.engine.call("lock_all", { project_root: root, source: "ide" });
        await this.onChanged();
        await this.refresh();
        this.post({ type: "status", ok: true, text: "All authorization sessions cleared." });
        return;
      }
      if (message.type === "securityRestoreIntegrity") {
        await this.engine.call("restore_policy_integrity", { project_root: root, source: "ide" });
        await this.onChanged();
        await this.refresh();
        this.post({ type: "status", ok: true, text: "Policy integrity signature restored." });
        return;
      }
      if (message.type === "securitySetDuration" && message.duration) {
        await setDefaultUnlockDuration(message.duration);
        this.post({ type: "status", ok: true, text: "Default unlock duration saved." });
        return;
      }
    } catch (error) {
      this.post({ type: "status", ok: false, text: error instanceof Error ? error.message : "CodeLock error" });
    }
  }

  private async resolvePolicyId(root: string, message: PanelMessage): Promise<string | undefined> {
    if (message.policyId) {
      return message.policyId;
    }
    const list = await this.policies.listPolicies(root);
    const idx =
      typeof message.policyIdx === "number"
        ? message.policyIdx
        : Number(message.policyIdx);
    if (Number.isInteger(idx) && idx >= 0) {
      const policy = list[idx];
      return policy?.policy_id;
    }
    return undefined;
  }

  private async deletePolicyFlow(root: string, message: PanelMessage): Promise<void> {
    const policyId = await this.resolvePolicyId(root, message);
    if (!policyId) {
      this.post({ type: "status", ok: false, text: "Policy not found." });
      return;
    }
    const list = await this.policies.listPolicies(root);
    const policy = list.find((p) => p.policy_id === policyId);
    const label = message.policyName || policy?.policy_name || "this policy";
    const choice = await vscode.window.showWarningMessage(
      `Delete policy "${label}" and remove all its protection rules?`,
      { modal: true },
      "Delete"
    );
    if (choice !== "Delete") {
      this.post({ type: "status", ok: true, text: "Delete cancelled." });
      return;
    }
    this.post({ type: "status", ok: true, text: `Deleting "${label}"…` });
    const result = await this.engine.call<{ removed: number }>("delete_policy", {
      project_root: root,
      policy_id: policyId,
      source: "ide",
    });
    if (!result.removed) {
      this.post({
        type: "status",
        ok: false,
        text: "Could not delete policy. Try removing protection from the Locks tab.",
      });
      return;
    }
    await this.onChanged();
    this.openTab = "policy";
    await this.refresh();
    this.post({ type: "status", ok: true, text: `Policy "${label}" deleted.` });
    void vscode.window.showInformationMessage(`Policy "${label}" deleted.`);
  }

  private async createPolicyFlow(root: string, templateId?: string): Promise<void> {
    this.post({ type: "status", ok: true, text: "Complete the prompts at the top of the window…" });
    void vscode.window.showInformationMessage("CodeLock: complete the Create Policy prompts at the top of the window.");
    const choice = await showProtectDialog({
      title: "Create Policy",
      targetLabel: "new policy",
      allowSaveAsPolicy: false,
    });
    if (!choice) {
      return;
    }
    const name = await vscode.window.showInputBox({
      title: "Policy name",
      prompt: "Example: Payroll Protection",
      ignoreFocusOut: true,
      validateInput: (v) => (v.trim() ? undefined : "Name is required."),
    });
    if (!name?.trim()) {
      return;
    }
    const description = await vscode.window.showInputBox({
      title: "Description (optional)",
      ignoreFocusOut: true,
    });
    const uris = await vscode.window.showOpenDialog({
      canSelectFiles: true,
      canSelectFolders: true,
      canSelectMany: true,
      openLabel: "Select resources",
      defaultUri: vscode.Uri.file(root),
      title: "Select files or folders for this policy",
    });
    if (!uris?.length) {
      return;
    }
    const policyId = crypto.randomBytes(8).toString("hex");
    if (templateId) {
      const status = await this.engine.call<ProjectStatus>("status", { project_root: root });
      const paths = uris.map((u) => u.fsPath);
      const policy = policyFromPreset(templateId, paths, {
        name: status.policy_name,
        enabled: status.policy_enabled,
        rules: status.rules,
      });
      await this.engine.call("set_policy", { project_root: root, policy, source: "ide" });
    }
    await this.policies.protectResources(
      root,
      uris.map((u) => u.fsPath),
      {
        mode: choice.mode,
        password: choice.password,
        policyId,
        policyName: name.trim(),
        description: description?.trim(),
      }
    );
    await this.onChanged();
    this.openTab = "policy";
    await this.refresh();
    this.post({ type: "status", ok: true, text: `Policy "${name}" created.` });
  }

  private async applyPolicyFlow(root: string, policyId: string): Promise<void> {
    const list = await this.policies.listPolicies(root);
    const policy = list.find((p) => p.policy_id === policyId);
    if (!policy) {
      this.post({ type: "status", ok: false, text: "Policy not found." });
      return;
    }
    this.post({ type: "status", ok: true, text: "Select files or folders to add to this policy…" });
    void vscode.window.showInformationMessage(
      `CodeLock: choose files in the dialog at the top of the window for "${policy.policy_name}".`
    );
    const uris = await vscode.window.showOpenDialog({
      canSelectFiles: true,
      canSelectFolders: true,
      canSelectMany: true,
      openLabel: "Apply policy",
      defaultUri: vscode.Uri.file(root),
      title: `Apply "${policy.policy_name}"`,
    });
    if (!uris?.length) {
      return;
    }
    await this.applyPolicyToPaths(
      root,
      policyId,
      uris.map((u) => relativeToRoot(root, u.fsPath)).filter(Boolean)
    );
  }

  private async applyPolicyToPaths(root: string, policyId: string, relativePaths: string[]): Promise<void> {
    const list = await this.policies.listPolicies(root);
    const policy = list.find((p) => p.policy_id === policyId);
    if (!policy) {
      this.post({ type: "status", ok: false, text: "Policy not found." });
      return;
    }
    const paths = minimalSelection(relativePaths);
    if (!paths.length) {
      this.post({ type: "status", ok: false, text: "No files selected." });
      return;
    }
    let password = undefined;
    if (policy.mode === "password") {
      password = await vscode.window.showInputBox({
        title: `Password for "${policy.policy_name}"`,
        prompt: "Enter the password for this policy group.",
        password: true,
        ignoreFocusOut: true,
      });
      if (!password) {
        return;
      }
    }
    let effectivePolicyId = policy.policy_id;
    if (effectivePolicyId.startsWith("direct:")) {
      effectivePolicyId = crypto.randomBytes(8).toString("hex");
    }
    await this.policies.protectResources(
      root,
      toAbsolutePaths(root, paths),
      {
        mode: policy.mode,
        password,
        policyId: effectivePolicyId,
        policyName: policy.policy_name,
        description: policy.description,
        lockId: policy.lock_id,
      }
    );
    await this.onChanged();
    await this.refresh();
    this.post({
      type: "status",
      ok: true,
      text: `Policy "${policy.policy_name}" applied to ${paths.length} item${paths.length === 1 ? "" : "s"}.`,
    });
  }

  private async editPolicyFlow(root: string, policyId: string): Promise<void> {
    const list = await this.policies.listPolicies(root);
    const policy = list.find((p) => p.policy_id === policyId);
    if (!policy) {
      this.post({ type: "status", ok: false, text: "Policy not found." });
      return;
    }
    void vscode.window.showInformationMessage(
      `CodeLock: edit policy "${policy.policy_name}" in the prompts at the top of the window.`
    );
    const name = await vscode.window.showInputBox({
      title: "Policy name",
      value: policy.policy_name,
      ignoreFocusOut: true,
      validateInput: (v) => (v.trim() ? undefined : "Name is required."),
    });
    if (!name?.trim()) {
      return;
    }
    const description = await vscode.window.showInputBox({
      title: "Description (optional)",
      value: policy.description || "",
      ignoreFocusOut: true,
    });
    const updated = await this.engine.call<{ updated: number }>("update_policy", {
      project_root: root,
      policy_id: policyId,
      policy_name: name.trim(),
      description: description?.trim() || "",
      source: "ide",
    });
    await this.onChanged();
    await this.refresh();
    if (!updated.updated) {
      this.post({ type: "status", ok: false, text: "Could not update policy." });
      return;
    }
    this.post({ type: "status", ok: true, text: `Policy "${name.trim()}" updated.` });
  }

  private post(payload: object): void {
    void this.panel?.webview.postMessage(payload);
  }
}

function resolveTreePath(root: string, relativePath: string): string {
  return path.join(root, ...relativePath.split("/"));
}

function minimalSelection(paths: string[]): string[] {
  const sorted = [...paths].sort((a, b) => a.length - b.length);
  const out: string[] = [];
  for (const entry of sorted) {
    if (!out.some((parent) => entry.startsWith(`${parent}/`))) {
      out.push(entry);
    }
  }
  return out;
}

function toAbsolutePaths(root: string, relativePaths: string[]): string[] {
  return minimalSelection(relativePaths).map((entry) => resolveTreePath(root, entry));
}

function emptySecurity(): SecurityStatus {
  return {
    recovery_configured: false,
    policy_integrity_verified: true,
    policy_signed: false,
    authorization_active: false,
    active_scopes: [],
    offline_mode: true,
    password_protection_active: false,
  };
}

function emptyStatus(): ProjectStatus {
  return {
    project_id: "",
    root_path: "",
    rule_count: 0,
    protected_count: 0,
    warn_count: 0,
    block_count: 0,
    allow_count: 0,
    password_count: 0,
    unlocked: false,
    unlock: null,
    has_password: false,
    policy_path: "",
    rules: [],
    policy_name: "CodeLock",
    policy_enabled: true,
  };
}
