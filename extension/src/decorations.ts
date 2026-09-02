import * as vscode from "vscode";
import { EngineClient } from "./engineClient";
import { coveringRule } from "./matching";
import { ProjectStatus } from "./types";
import { relativeToRoot, workspaceRoot } from "./workspace";

export class ProtectionDecorations implements vscode.FileDecorationProvider {
  private readonly emitter = new vscode.EventEmitter<vscode.Uri | vscode.Uri[] | undefined>();
  readonly onDidChangeFileDecorations = this.emitter.event;
  private status: ProjectStatus | undefined;

  constructor(private readonly engine: EngineClient) {}

  refresh(): void {
    this.status = undefined;
    this.emitter.fire(undefined);
  }

  async provideFileDecoration(uri: vscode.Uri): Promise<vscode.FileDecoration | undefined> {
    const root = workspaceRoot(uri);
    if (!root) {
      return undefined;
    }
    try {
      if (!this.status || this.status.root_path !== root) {
        this.status = await this.engine.call<ProjectStatus>("status", { project_root: root });
      }
    } catch {
      return undefined;
    }
    const relative = relativeToRoot(root, uri.fsPath);
    const match = coveringRule(this.status.rules, relative);
    if (!match) {
      return undefined;
    }
    const label = match.unlocked
      ? "unlocked — you can edit until you lock it again"
      : modeLabel(match.mode || match.decision || "password");
    const color = match.unlocked
      ? new vscode.ThemeColor("testing.iconPassed")
      : new vscode.ThemeColor("list.warningForeground");
    const decoration = new vscode.FileDecoration(match.unlocked ? "🔓" : "🔒", `CodeLock: ${label}`, color);
    decoration.propagate = Boolean(match.path.endsWith("/**") || match.path.endsWith("/*"));
    return decoration;
  }
}

function modeLabel(mode: string): string {
  switch (mode) {
    case "block":
      return "blocked — cannot be changed";
    case "warn":
      return "asks before changing";
    case "allow":
      return "allowed";
    default:
      return "password required to open or edit";
  }
}
