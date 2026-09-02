import * as path from "path";
import * as vscode from "vscode";
import { EngineClient } from "./engineClient";
import { ProjectStatus } from "./types";
import { TreeNode, indexWorkspace } from "./workspaceIndex";
import { workspaceRoot } from "./workspace";

export class ProtectionTreeProvider implements vscode.TreeDataProvider<FileTreeItem> {
  private readonly emitter = new vscode.EventEmitter<FileTreeItem | undefined>();
  readonly onDidChangeTreeData = this.emitter.event;
  private nodes: TreeNode[] = [];
  private status: ProjectStatus | undefined;
  private root: string | undefined;

  constructor(private readonly engine: EngineClient) {}

  refresh(): void {
    this.nodes = [];
    this.status = undefined;
    this.emitter.fire(undefined);
  }

  getTreeItem(element: FileTreeItem): vscode.TreeItem {
    return element;
  }

  async getChildren(element?: FileTreeItem): Promise<FileTreeItem[]> {
    if (element) {
      return (element.node.children || []).map((child) => this.item(child));
    }
    const root = workspaceRoot();
    if (!root) {
      return [FileTreeItem.message("Open a folder to use CodeLock")];
    }
    this.root = root;
    try {
      this.status = await this.engine.call<ProjectStatus>("status", { project_root: root });
    } catch {
      return [
        FileTreeItem.action("Engine unavailable — click to retry setup", "codelock.retryEngine"),
        FileTreeItem.action("Open CodeLock panel", "codelock.openCodeLock"),
      ];
    }
    this.nodes = await indexWorkspace(this.status.rules);
    const heading = FileTreeItem.message(`${this.status.protected_count} locked`);
    return [heading, ...this.nodes.map((node) => this.item(node))];
  }

  private item(node: TreeNode): FileTreeItem {
    const uri = this.root ? vscode.Uri.file(path.join(this.root, ...node.path.split("/"))) : undefined;
    return new FileTreeItem(node, uri);
  }
}

class FileTreeItem extends vscode.TreeItem {
  constructor(
    readonly node: TreeNode,
    uri?: vscode.Uri
  ) {
    super(
      node.name,
      node.kind === "folder" ? vscode.TreeItemCollapsibleState.Collapsed : vscode.TreeItemCollapsibleState.None
    );
    if (uri) {
      this.resourceUri = uri;
    }
    this.contextValue = node.kind;
    if (node.unlocked) {
      this.description = "unlocked";
      this.iconPath = new vscode.ThemeIcon("unlock");
    } else if (node.locked) {
      this.description = "locked";
      this.iconPath = new vscode.ThemeIcon("lock");
    } else if (node.covered) {
      this.description = "in locked folder";
      this.iconPath = new vscode.ThemeIcon("lock");
    }
    this.tooltip = node.covered || node.locked
      ? `${node.path}\nProtected by CodeLock`
      : node.path;
    if (uri && node.kind === "file") {
      this.command = { command: "vscode.open", title: "Open", arguments: [uri] };
    }
  }

  static message(label: string): FileTreeItem {
    const item = new FileTreeItem({ name: label, path: "", kind: "file", locked: false, covered: false, unlocked: false, children: [] });
    item.collapsibleState = vscode.TreeItemCollapsibleState.None;
    item.iconPath = new vscode.ThemeIcon("info");
    return item;
  }

  static action(label: string, command: string): FileTreeItem {
    const item = FileTreeItem.message(label);
    item.command = { command, title: label };
    item.iconPath = new vscode.ThemeIcon("warning");
    return item;
  }
}
