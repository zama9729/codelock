import * as vscode from "vscode";
import { EngineClient } from "./engineClient";
import { ProjectStatus } from "./types";
import { workspaceRoot } from "./workspace";

export class StatusBar {
  private readonly item: vscode.StatusBarItem;

  constructor(private readonly engine: EngineClient) {
    this.item = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 100);
    this.item.command = "codelock.openCodeLock";
    this.item.text = "$(lock) CodeLock";
    this.item.tooltip = "CodeLock";
    this.item.show();
  }

  async refresh(): Promise<void> {
    const root = workspaceRoot();
    if (!root || !this.engine.available) {
      this.item.text = "$(lock) CodeLock";
      this.item.tooltip = this.engine.available
        ? "CodeLock"
        : "CodeLock engine unavailable";
      return;
    }
    try {
      const status = await this.engine.call<ProjectStatus>("status", { project_root: root });
      const count = status.protected_count;
      this.item.text = count > 0 ? `$(lock) ${count} Protected` : "$(lock) CodeLock";
      const unlock = status.unlocked ? "Authorization active" : "Locked";
      this.item.tooltip = `CodeLock — ${count} protected resources\n${unlock}`;
    } catch {
      this.item.text = "$(lock) CodeLock";
    }
  }

  dispose(): void {
    this.item.dispose();
  }
}
