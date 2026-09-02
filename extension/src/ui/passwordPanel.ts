import * as vscode from "vscode";

export async function promptPassword(relativePath: string, explanation?: string): Promise<string | undefined> {
  return vscode.window.showInputBox({
    title: "CodeLock",
    prompt: explanation || `This file is locked:\n${relativePath}`,
    password: true,
    ignoreFocusOut: true,
    placeHolder: "Password",
  });
}
