import * as vscode from "vscode";

import { EngineClient } from "./engineClient";

export function lockSessionsOnIdeClose(): boolean {
  return vscode.workspace.getConfiguration("codelock").get<boolean>("lockSessionsOnIdeClose", false);
}

export async function lockAllWorkspaceSessions(
  engine: EngineClient,
  source = "ide"
): Promise<void> {
  if (!engine.available) {
    return;
  }
  for (const folder of vscode.workspace.workspaceFolders ?? []) {
    try {
      await engine.call("lock_all", {
        project_root: folder.uri.fsPath,
        source,
      });
    } catch {
      // Engine may already be shutting down.
    }
  }
}

export async function lockSessionsOnStartup(engine: EngineClient): Promise<void> {
  if (!lockSessionsOnIdeClose()) {
    return;
  }
  await lockAllWorkspaceSessions(engine, "ide_startup");
}
