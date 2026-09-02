import * as vscode from "vscode";

import { EngineClient } from "./engineClient";
import { EngineUnavailableError } from "./types";
import { workspaceRoot } from "./workspace";

export const CODELOCK_STUB_PREFIX = "---CODELOCK-PROTECTED---";

export function isStubContent(text: string): boolean {
  return text.startsWith(CODELOCK_STUB_PREFIX);
}

export function encryptedDocumentUri(projectRoot: string, relativePath: string): vscode.Uri {
  const normalized = relativePath.replace(/\\/g, "/").replace(/^\/+/, "");
  return vscode.Uri.from({
    scheme: "codelock",
    path: `/${normalized}`,
    query: encodeURIComponent(projectRoot),
  });
}

export class EncryptedContentProvider implements vscode.TextDocumentContentProvider {
  private readonly changes = new vscode.EventEmitter<vscode.Uri>();
  readonly onDidChange = this.changes.event;

  constructor(private readonly engine: EngineClient) {}

  refresh(uri: vscode.Uri): void {
    this.changes.fire(uri);
  }

  async provideTextDocumentContent(uri: vscode.Uri): Promise<string> {
    const projectRoot = decodeURIComponent(uri.query);
    const relativePath = uri.path.replace(/^\/+/, "");
    try {
      const payload = await this.engine.call<{ content: string }>("read_content", {
        project_root: projectRoot,
        path: relativePath,
        source: "ide",
      });
      return payload.content;
    } catch (error) {
      if (error instanceof EngineUnavailableError) {
        return "CodeLock engine is unavailable.";
      }
      return "CodeLock protected resource. Access denied.";
    }
  }
}

export async function openDecryptedDocument(
  engine: EngineClient,
  fileUri: vscode.Uri,
  relativePath: string
): Promise<void> {
  const root = workspaceRoot(fileUri);
  if (!root) {
    return;
  }
  const virtual = encryptedDocumentUri(root, relativePath);
  const document = await vscode.workspace.openTextDocument(virtual);
  await vscode.window.showTextDocument(document, { preview: false });
}
