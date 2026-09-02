import * as vscode from "vscode";

import { CODELOCK_STUB_PREFIX } from "./encryptedContent";
import { EngineClient } from "./engineClient";
import { EvaluationResult, EngineUnavailableError } from "./types";
import { workspaceRoot } from "./workspace";

/** Fail-closed read: returns undefined when access is not authorized. */
export async function guardedReadFile(
  engine: EngineClient,
  uri: vscode.Uri
): Promise<Uint8Array | undefined> {
  if (uri.scheme !== "file") {
    return vscode.workspace.fs.readFile(uri);
  }
  const root = workspaceRoot(uri);
  if (!root || !engine.available) {
    return undefined;
  }
  try {
    const result = await engine.call<EvaluationResult>("evaluate", {
      project_root: root,
      path: uri.fsPath,
      operation: "READ",
      source: "ide",
      provenance_source: "unknown",
    });
    if (result.decision !== "allow") {
      return undefined;
    }
    const raw = await vscode.workspace.fs.readFile(uri);
    if (Buffer.from(raw).toString("utf8", 64).startsWith(CODELOCK_STUB_PREFIX)) {
      return undefined;
    }
    return raw;
  } catch (error) {
    if (error instanceof EngineUnavailableError) {
      return undefined;
    }
    return undefined;
  }
}

export async function isReadDenied(engine: EngineClient, uri: vscode.Uri): Promise<boolean> {
  if (uri.scheme !== "file") {
    return false;
  }
  const root = workspaceRoot(uri);
  if (!root || !engine.available) {
    return true;
  }
  try {
    const result = await engine.call<EvaluationResult>("evaluate", {
      project_root: root,
      path: uri.fsPath,
      operation: "READ",
      source: "ide",
      provenance_source: "unknown",
    });
    return result.decision !== "allow";
  } catch {
    return true;
  }
}
