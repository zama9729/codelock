import * as vscode from "vscode";
import { EngineClient } from "./engineClient";
import { AuditEvent } from "./types";
import { requireRoot } from "./workspace";

export async function showAudit(engine: EngineClient, uri?: vscode.Uri): Promise<void> {
  const root = requireRoot(uri);
  const payload = await engine.call<{ events: AuditEvent[] }>("audit", {
    project_root: root,
    limit: 100,
  });
  const events = payload.events ?? [];
  const lines = ["# CodeLock Audit", "", `Project: \`${root}\``, ""];
  if (!events.length) {
    lines.push("No audit events.");
  }
  for (const event of events) {
    lines.push(`## ${event.timestamp}`);
    lines.push("");
    lines.push(`Operation: ${event.operation}`);
    lines.push(`File: \`${event.path}\``);
    if (event.mode) {
      lines.push(`Protection: ${event.mode.toUpperCase()}`);
    }
    lines.push(`Result: ${event.result}`);
    if (event.authorization) {
      lines.push(`Authorization: ${event.authorization}`);
    }
    if (event.source && event.source !== "unknown") {
      lines.push(`Source: ${event.source}`);
    }
    if (event.reason) {
      lines.push(`Reason: ${event.reason}`);
    }
    lines.push("");
  }
  const document = await vscode.workspace.openTextDocument({
    content: lines.join("\n"),
    language: "markdown",
  });
  await vscode.window.showTextDocument(document, { preview: true });
}
