import * as vscode from "vscode";
import { EngineClient } from "./engineClient";
import { requireRoot, workspaceRoot } from "./workspace";
import { PolicyService } from "./policyService";

/** Best-effort menu context for the active editor file. */
export class ContextState {
  constructor(
    private readonly engine: EngineClient,
    private readonly policies: PolicyService
  ) {}

  async refresh(uri?: vscode.Uri): Promise<void> {
    const target = uri ?? vscode.window.activeTextEditor?.document.uri;
    const root = target ? workspaceRoot(target) : workspaceRoot();
    if (!target || !root || target.scheme !== "file") {
      await this.set("none");
      return;
    }
    try {
      const state = await this.policies.getResourceState(root, target.fsPath);
      if (!state.protected) {
        await this.set("unprotected");
        return;
      }
      if (state.unlocked) {
        await this.set("unlocked", state.mode);
        return;
      }
      await this.set(state.mode, state.mode);
    } catch {
      await this.set("none");
    }
  }

  private async set(menuState: string, mode = ""): Promise<void> {
    await vscode.commands.executeCommand("setContext", "codelock.menuState", menuState);
    await vscode.commands.executeCommand("setContext", "codelock.activeMode", mode);
    await vscode.commands.executeCommand("setContext", "codelock.activeProtected", menuState !== "unprotected" && menuState !== "none");
    await vscode.commands.executeCommand("setContext", "codelock.activeUnlocked", menuState === "unlocked");
    await vscode.commands.executeCommand("setContext", "codelock.showUnlock", menuState === "password");
    await vscode.commands.executeCommand("setContext", "codelock.showLockAgain", menuState === "unlocked");
    await vscode.commands.executeCommand("setContext", "codelock.showChange", menuState !== "unprotected" && menuState !== "none");
    await vscode.commands.executeCommand("setContext", "codelock.showRemove", menuState !== "unprotected" && menuState !== "none");
    await vscode.commands.executeCommand("setContext", "codelock.showProtect", menuState === "unprotected" || menuState === "none");
  }

  async refreshProject(): Promise<void> {
    try {
      const root = requireRoot();
      await this.engine.call("status", { project_root: root });
    } catch {
      // workspace not open
    }
    await this.refresh();
  }
}
