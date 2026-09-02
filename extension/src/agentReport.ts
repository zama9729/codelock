import * as vscode from "vscode";

export interface BlockedEdit {
  path: string;
  operation: string;
  reason: string;
}

/** Tracks files CodeLock blocked so users (and AI workflows) get a clear summary. */
export class AgentBlockReporter {
  private readonly blocked = new Map<string, BlockedEdit>();
  private flushTimer: ReturnType<typeof setTimeout> | undefined;

  constructor(private readonly output: vscode.OutputChannel) {}

  record(path: string, operation: string, reason = "Password required") {
    this.blocked.set(path, { path, operation, reason });
    this.scheduleFlush();
  }

  clear() {
    this.blocked.clear();
    if (this.flushTimer) {
      clearTimeout(this.flushTimer);
      this.flushTimer = undefined;
    }
  }

  summaryText(): string {
    if (!this.blocked.size) {
      return "";
    }
    const lines = [...this.blocked.values()].map(
      (item) => `  • ${item.path} (${item.operation.toLowerCase()}) — ${item.reason}`
    );
    return [
      "CodeLock blocked edits to the following protected files:",
      ...lines,
      "",
      "These files are policy-locked. AI agents and the IDE cannot change them without the correct CodeLock password.",
      "Unlock them in CodeLock, or paste this summary into your AI chat so it knows what was skipped.",
    ].join("\n");
  }

  async flush(notify = true): Promise<void> {
    if (!this.blocked.size) {
      return;
    }
    const text = this.summaryText();
    this.output.appendLine("\n--- CodeLock blocked edits ---");
    this.output.appendLine(text);
    this.output.appendLine("---\n");
    if (notify) {
      const copy = "Copy summary";
      const open = "Open CodeLock";
      const choice = await vscode.window.showWarningMessage(
        `CodeLock blocked ${this.blocked.size} protected file edit(s). AI changes were skipped.`,
        copy,
        open
      );
      if (choice === copy) {
        await vscode.env.clipboard.writeText(text);
        void vscode.window.showInformationMessage("CodeLock summary copied to clipboard.");
      }
      if (choice === "Open CodeLock") {
                void vscode.commands.executeCommand("codelock.openCodeLock");
      }
    }
    this.blocked.clear();
  }

  private scheduleFlush() {
    if (this.flushTimer) {
      clearTimeout(this.flushTimer);
    }
    this.flushTimer = setTimeout(() => {
      void this.flush();
    }, 2500);
  }
}

export async function promptPasswordWithAttempts(
  relativePath: string,
  attempt: number,
  maxAttempts: number,
  context: "open" | "edit",
  action = context === "open" ? "VIEW" : "EDIT"
): Promise<string | undefined> {
  const left = maxAttempts - attempt + 1;
  const hint =
    left === maxAttempts
      ? "This resource is protected by CodeLock."
      : `Incorrect password. ${left} attempt${left === 1 ? "" : "s"} left.`;
  return vscode.window.showInputBox({
    title: "CodeLock authorization required",
    prompt: `${hint}\n\nResource: ${relativePath}\nRequested action: ${action}`,
    password: true,
    ignoreFocusOut: true,
    placeHolder: "Password",
  });
}
