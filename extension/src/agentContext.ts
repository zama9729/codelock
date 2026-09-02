import * as vscode from "vscode";

const AGENT_WINDOW_MS = 8000;
const BULK_EDIT_CHARS = 150;

let agentUntil = 0;

/** Mark recent activity as agent-driven (Composer, bulk applyEdit, etc.). */
export function markAgentActivity(durationMs = AGENT_WINDOW_MS): void {
  agentUntil = Math.max(agentUntil, Date.now() + durationMs);
}

export function isAgentActivity(): boolean {
  if (Date.now() < agentUntil) {
    return true;
  }
  if (process.env.CURSOR_AGENT === "1" || process.env.CODELOCK_AGENT === "1") {
    return true;
  }
  const agentExt = vscode.extensions.getExtension("cursor.cursor-agent");
  return Boolean(agentExt?.isActive);
}

/** Detect bulk document edits typical of AI agents (not single-key typing). */
export function registerAgentEditDetection(context: vscode.ExtensionContext): void {
  context.subscriptions.push(
    vscode.workspace.onDidChangeTextDocument((event) => {
      if (!event.contentChanges.length) {
        return;
      }
      const delta = event.contentChanges.reduce(
        (sum, change) => sum + change.text.length + (change.rangeLength || 0),
        0
      );
      if (delta >= BULK_EDIT_CHARS || event.contentChanges.length >= 2) {
        markAgentActivity();
      }
    })
  );
}
