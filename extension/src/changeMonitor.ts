/** Extension change monitor — detect external file modifications. */
import * as vscode from "vscode";

import { EngineClient } from "./engineClient";
import { guardedReadFile } from "./protectedFs";
import { resolveProvenance } from "./provenance";
import { workspaceRoot } from "./workspace";

export class ChangeMonitor {
  private watcher: vscode.FileSystemWatcher | undefined;
  private readonly debounce = new Map<string, ReturnType<typeof setTimeout>>();

  constructor(
    private readonly engine: EngineClient,
    private readonly output: vscode.OutputChannel
  ) {}

  start(context: vscode.ExtensionContext): void {
    const root = workspaceRoot();
    if (!root) {
      return;
    }
    this.watcher = vscode.workspace.createFileSystemWatcher(
      new vscode.RelativePattern(root, "**/*")
    );
    const schedule = (uri: vscode.Uri, operation: string, provenanceSource: string) => {
      const key = uri.fsPath;
      const pending = this.debounce.get(key);
      if (pending) {
        clearTimeout(pending);
      }
      this.debounce.set(
        key,
        setTimeout(() => {
          void this.report(uri, operation, provenanceSource);
        }, 400)
      );
    };
    this.watcher.onDidChange((uri) => schedule(uri, "EDIT", "external"));
    this.watcher.onDidCreate((uri) => schedule(uri, "CREATE", "external"));
    this.watcher.onDidDelete((uri) => schedule(uri, "DELETE", "external"));
    context.subscriptions.push(this.watcher);
    context.subscriptions.push(
      vscode.workspace.onDidSaveTextDocument((doc) => {
        const provenance = resolveProvenance(doc.uri);
        void this.report(doc.uri, "EDIT", provenance.source, provenance.confidence, provenance.adapter);
      })
    );
  }

  private async report(
    uri: vscode.Uri,
    operation: string,
    provenanceSource: string,
    confidence = "unknown",
    adapter = ""
  ): Promise<void> {
    const root = workspaceRoot(uri);
    if (!root) {
      return;
    }
    try {
      let content: string | undefined;
      try {
        if (operation === "EDIT" && (await vscode.workspace.fs.stat(uri)).type === vscode.FileType.File) {
          const raw = await guardedReadFile(this.engine, uri);
          content = raw ? Buffer.from(raw).toString("utf8") : undefined;
        }
      } catch {
        content = undefined;
      }
      const result = await this.engine.call<{
        changed: boolean;
        decision: string;
        provenance_source: string;
      }>("reconcile_external_change", {
        project_root: root,
        path: uri.fsPath,
        operation,
        provenance_source: provenanceSource,
        provenance_confidence: confidence,
        provenance_adapter: adapter,
        content,
        source: "ide",
      });
      if (result.changed) {
        void vscode.window.showWarningMessage(
          `CodeLock: protected file changed externally — ${uri.fsPath.split(/[/\\]/).pop()}`
        );
      }
    } catch (error) {
      this.output.appendLine(
        `ChangeMonitor: ${error instanceof Error ? error.message : "reconcile failed"}`
      );
    }
  }
}
