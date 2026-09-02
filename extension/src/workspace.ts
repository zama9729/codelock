import * as path from "path";
import * as vscode from "vscode";

export function workspaceRoot(uri?: vscode.Uri): string | undefined {
  if (uri) {
    const folder = vscode.workspace.getWorkspaceFolder(uri);
    if (folder) {
      return folder.uri.fsPath;
    }
  }
  return vscode.workspace.workspaceFolders?.[0]?.uri.fsPath;
}

export function relativeToRoot(root: string, target: string): string {
  return path.relative(root, target).split(path.sep).join("/");
}

export function requireRoot(uri?: vscode.Uri): string {
  const root = workspaceRoot(uri);
  if (!root) {
    throw new Error("Open a workspace folder to use CodeLock.");
  }
  return root;
}
