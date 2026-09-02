import * as vscode from "vscode";

import { isAgentActivity } from "./agentContext";

export interface ResolvedProvenance {
  source: string;
  confidence: string;
  adapter: string;
}

/** Resolve edit source — never treat active-editor focus as proof of a human edit. */
export function resolveProvenance(_uri?: vscode.Uri): ResolvedProvenance {
  if (isAgentActivity()) {
    return { source: "ai", confidence: "high", adapter: "cursor-agent" };
  }

  return { source: "unknown", confidence: "unknown", adapter: "" };
}

export function provenanceFromGit(): ResolvedProvenance {
  return { source: "git", confidence: "medium", adapter: "git-scm" };
}

export function provenanceFromTerminal(): ResolvedProvenance {
  return { source: "terminal", confidence: "low", adapter: "terminal" };
}
