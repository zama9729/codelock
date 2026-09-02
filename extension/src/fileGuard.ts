import * as vscode from "vscode";

import { showBlocked, showEngineUnavailable } from "./dialogs";

import { AgentBlockReporter, promptPasswordWithAttempts } from "./agentReport";

import { EngineClient } from "./engineClient";

import { getDefaultUnlockDuration } from "./unlockDuration";

import { EvaluationResult, EngineUnavailableError } from "./types";

import { resolveProvenance } from "./provenance";

import { workspaceRoot } from "./workspace";

import { isStubContent, openDecryptedDocument } from "./encryptedContent";



const MAX_PASSWORD_ATTEMPTS = 3;



export class FileGuard {

  private readonly originals = new Map<string, string>();

  private readonly allowedSaves = new Set<string>();

  private readonly handledSaves = new Set<string>();

  private readonly admitted = new Set<string>();

  private readonly closing = new Set<string>();

  private prompting = false;

  private readonly editAuthorized = new Set<string>();

  private readonly editBlocked = new Set<string>();

  private readonly blockNotified = new Set<string>();



  constructor(

    private readonly engine: EngineClient,

    private readonly output: vscode.OutputChannel,

    private readonly reporter: AgentBlockReporter,

    private readonly onChange: () => void

  ) {}



  register(context: vscode.ExtensionContext): void {

    context.subscriptions.push(

      vscode.workspace.onWillSaveTextDocument((event) => {

        event.waitUntil(this.beforeSave(event.document));

      }),

      vscode.workspace.onDidSaveTextDocument((document) => {

        void this.afterSave(document);

      }),

      vscode.workspace.onDidOpenTextDocument((document) => {

        this.originals.set(document.uri.toString(), document.getText());

        void this.gateOpen(document);

        void this.syncEditState(document.uri);

      }),

      vscode.window.onDidChangeActiveTextEditor((editor) => {

        if (editor) {

          void this.gateOpen(editor.document);

        }

      }),

      vscode.workspace.onWillCreateFiles((event) => {

        event.waitUntil(this.beforePaths(event.files, "CREATE"));

      }),

      vscode.workspace.onWillDeleteFiles((event) => {

        event.waitUntil(this.beforePaths(event.files, "DELETE"));

      }),

      vscode.workspace.onWillRenameFiles((event) => {

        event.waitUntil(this.beforePaths(event.files.map((item) => item.oldUri), "RENAME"));

      }),

      vscode.workspace.onDidChangeTextDocument((event) => {

        void this.onDocumentChange(event);

      })

    );

  }



  async refreshReadonly(): Promise<void> {

    this.admitted.clear();

    this.editAuthorized.clear();

    this.editBlocked.clear();

    this.blockNotified.clear();

    for (const document of vscode.workspace.textDocuments) {

      if (document.uri.scheme === "file") {

        void this.syncEditState(document.uri);

      }

    }

    this.onChange();

  }



  forgetAccess(): void {

    this.admitted.clear();

    this.editAuthorized.clear();

    this.editBlocked.clear();

    this.blockNotified.clear();

  }



  private async gateOpen(document: vscode.TextDocument): Promise<void> {

    if (document.uri.scheme !== "file" || this.prompting) {

      return;

    }

    const key = document.uri.toString();

    if (this.admitted.has(key) || this.closing.has(key)) {

      return;

    }

    const root = workspaceRoot(document.uri);

    if (!root) {

      return;

    }

    if (isStubContent(document.getText())) {

      const relative = vscode.workspace.asRelativePath(document.uri, false);

      await this.closeLocked(document);

      const unlocked = await this.unlockWithRetries(root, document.uri.fsPath, relative, "open");

      if (unlocked) {

        await openDecryptedDocument(this.engine, document.uri, relative);

        this.onChange();

      }

      return;

    }

    let result: EvaluationResult;

    try {

      result = await this.engine.call<EvaluationResult>("evaluate", {
        project_root: root,
        path: document.uri.fsPath,
        operation: "READ",
        source: "ide",
        ...this.provenanceParams(document.uri),
      });
    } catch (error) {

      if (error instanceof EngineUnavailableError) {

        await this.handleEngineDown();

      }

      await this.closeLocked(document);

      return;

    }

    if (result.decision === "allow") {

      this.admitted.add(key);

      this.editAuthorized.add(key);

      this.editBlocked.delete(key);

      return;

    }

    if (result.decision === "warn") {

      this.admitted.add(key);

      this.editAuthorized.add(key);

      return;

    }

    if (result.decision !== "require_password") {

      await showBlocked(result.relative_path, result.mode, result.explanation);

      await this.closeLocked(document);

      return;

    }

    const unlocked = await this.unlockWithRetries(root, document.uri.fsPath, result.relative_path, "open");

    if (unlocked) {

      this.admitted.add(key);

      this.editAuthorized.add(key);

      this.editBlocked.delete(key);

      if (isStubContent(document.getText())) {

        await this.closeLocked(document);

        await openDecryptedDocument(this.engine, document.uri, result.relative_path);

      }

      this.onChange();

      return;

    }

    await this.closeLocked(document);

  }



  private async closeLocked(document: vscode.TextDocument): Promise<void> {

    const key = document.uri.toString();

    this.closing.add(key);

    const tabs = vscode.window.tabGroups.all.flatMap((group) => group.tabs).filter((tab) => {

      const input = tab.input;

      return input instanceof vscode.TabInputText && input.uri.toString() === key;

    });

    if (tabs.length) {

      await vscode.window.tabGroups.close(tabs, true);

    }

  }



  private async beforeSave(document: vscode.TextDocument): Promise<void> {

    if (document.uri.scheme !== "file") {

      return;

    }

    this.handledSaves.add(document.uri.toString());

    const allowed = await this.authorize(document.uri, "MODIFY");

    if (allowed) {

      this.allowedSaves.add(document.uri.toString());

      this.editAuthorized.add(document.uri.toString());

      this.editBlocked.delete(document.uri.toString());

      this.originals.set(document.uri.toString(), document.getText());

      return;

    }

    await this.revert(document);

  }



  private async afterSave(document: vscode.TextDocument): Promise<void> {

    const key = document.uri.toString();

    if (this.handledSaves.delete(key)) {

      this.allowedSaves.delete(key);

      return;

    }

    const allowed = await this.authorize(document.uri, "MODIFY");

    if (allowed) {

      this.originals.set(key, document.getText());

      return;

    }

    await this.revert(document);

  }



  private async beforePaths(files: readonly vscode.Uri[], operation: string): Promise<void> {

    for (const uri of files) {

      const allowed = await this.authorize(uri, operation);

      if (!allowed) {

        throw new Error("CodeLock blocked this file operation.");

      }

    }

  }



  private async authorize(uri: vscode.Uri, operation: string): Promise<boolean> {

    const root = workspaceRoot(uri);

    if (!root) {

      return true;

    }

    let result: EvaluationResult;

    try {

      result = await this.engine.call<EvaluationResult>("evaluate", {
        project_root: root,
        path: uri.fsPath,
        operation,
        source: "ide",
        ...this.provenanceParams(uri),
      });
    } catch (error) {
      if (error instanceof EngineUnavailableError) {
        await this.handleEngineDown();
        return false;
      }
      void vscode.window.showErrorMessage(error instanceof Error ? error.message : "CodeLock error");
      return false;
    }

    if (result.decision === "allow") {

      this.editAuthorized.add(uri.toString());

      this.editBlocked.delete(uri.toString());

      return true;

    }

    if (result.decision === "warn") {

      const provenance = resolveProvenance(uri);

      if (provenance.source === "ai") {

        await showBlocked(

          result.relative_path,

          result.mode,

          "AI and automated agents cannot modify protected files."

        );

        this.reporter.record(result.relative_path, operation, "Blocked for AI — confirmation not available");

        return false;

      }

      const choice = await vscode.window.showWarningMessage(

        `CodeLock protection\n\nThis file is protected.\n\nAllow modification?`,

        { modal: true },

        "Allow once",

        "Cancel"

      );

      if (choice !== "Allow once") {

        this.reporter.record(result.relative_path, operation, "Modification cancelled");

        return false;

      }

      const confirmed = await this.engine.call<EvaluationResult>("evaluate", {
        project_root: root,
        path: uri.fsPath,
        operation,
        source: "ide",
        confirmed: true,
        ...this.provenanceParams(uri),
      });

      if (confirmed.decision === "allow") {

        this.editAuthorized.add(uri.toString());

        this.editBlocked.delete(uri.toString());

        return true;

      }

      return false;

    }

    if (result.decision === "require_password") {

      const provenance = resolveProvenance(uri);

      if (provenance.source === "ai") {

        await showBlocked(

          result.relative_path,

          result.mode,

          "AI and automated agents cannot modify protected files."

        );

        this.reporter.record(result.relative_path, operation, "Blocked for AI — password unlock is not available");

        return false;

      }

      if (this.prompting) {

        return false;

      }

      const ok = await this.unlockWithRetries(root, uri.fsPath, result.relative_path, "edit");

      if (!ok) {

        this.reporter.record(result.relative_path, operation, "Password required — 3 attempts failed");

      } else {

        this.editAuthorized.add(uri.toString());

        this.editBlocked.delete(uri.toString());

      }

      this.onChange();

      return ok;

    }

    await showBlocked(result.relative_path, result.mode, result.explanation);

    this.reporter.record(result.relative_path, operation, result.reason || "Blocked by policy");

    this.onChange();

    return false;

  }



  private async unlockWithRetries(

    projectRoot: string,

    fsPath: string,

    relativePath: string,

    context: "open" | "edit"

  ): Promise<boolean> {

    this.prompting = true;

    try {

      for (let attempt = 1; attempt <= MAX_PASSWORD_ATTEMPTS; attempt++) {

        const password = await promptPasswordWithAttempts(relativePath, attempt, MAX_PASSWORD_ATTEMPTS, context);

        if (!password) {

          return false;

        }

        try {

          await this.engine.call("unlock", {

            project_root: projectRoot,

            path: fsPath,

            password,

            duration: getDefaultUnlockDuration(),

            source: "ide",

          });

          return true;

        } catch {

          if (attempt === MAX_PASSWORD_ATTEMPTS) {

            void vscode.window.showErrorMessage(

              `CodeLock: incorrect password for ${relativePath}. Changes to this file were skipped.`

            );

            return false;

          }

          void vscode.window.showWarningMessage(

            `Incorrect password. ${MAX_PASSWORD_ATTEMPTS - attempt} attempt(s) left for ${relativePath}.`

          );

        }

      }

      return false;

    } finally {

      this.prompting = false;

    }

  }



  private async isResourceProtected(uri: vscode.Uri): Promise<boolean> {
    const root = workspaceRoot(uri);
    if (!root || !this.engine.available) {
      return false;
    }
    try {
      const state = await this.engine.call<{ protected: boolean }>("resource_state", {
        project_root: root,
        path: uri.fsPath,
      });
      return Boolean(state.protected);
    } catch {
      return false;
    }
  }

  private async syncEditState(uri: vscode.Uri): Promise<void> {

    const key = uri.toString();

    const root = workspaceRoot(uri);

    if (!root) {

      return;

    }

    if (!this.engine.available) {
      this.editBlocked.delete(key);
      this.editAuthorized.delete(key);
      return;
    }

    try {

      const result = await this.engine.call<EvaluationResult>("evaluate", {
        project_root: root,
        path: uri.fsPath,
        operation: "MODIFY",
        source: "ide",
        ...this.provenanceParams(uri),
      });

      if (result.decision === "allow" || result.authorized) {

        this.editAuthorized.add(key);

        this.editBlocked.delete(key);

        return;

      }

      const protectedResource = await this.isResourceProtected(uri);
      if (!protectedResource) {
        this.editAuthorized.add(key);
        this.editBlocked.delete(key);
        return;
      }

      this.editAuthorized.delete(key);

      this.editBlocked.add(key);

    } catch {

      const protectedResource = await this.isResourceProtected(uri);
      if (protectedResource) {
        this.editAuthorized.delete(key);
        this.editBlocked.add(key);
      } else {
        this.editAuthorized.delete(key);
        this.editBlocked.delete(key);
      }

    }

  }



  private async onDocumentChange(event: vscode.TextDocumentChangeEvent): Promise<void> {

    const document = event.document;

    if (document.uri.scheme !== "file" || !event.contentChanges.length) {

      return;

    }

    const key = document.uri.toString();

    if (this.allowedSaves.has(key) || this.closing.has(key) || this.editAuthorized.has(key)) {

      return;

    }

    if (!this.editBlocked.has(key)) {

      await this.syncEditState(document.uri);

    }

    if (!this.editBlocked.has(key)) {

      return;

    }

    const protectedResource = await this.isResourceProtected(document.uri);
    if (!protectedResource) {
      this.editBlocked.delete(key);
      return;
    }

    await this.revert(document);

    const provenance = resolveProvenance(document.uri);

    const relative = document.uri.fsPath.split(/[/\\]/).pop() || document.fileName;

    this.reporter.record(relative, "EDIT", provenance.source === "ai" ? "AI edit blocked immediately" : "Protected — unlock to edit");

    if (!this.blockNotified.has(key)) {

      this.blockNotified.add(key);

      if (provenance.source === "ai") {

        void vscode.window.showErrorMessage(

          `CodeLock blocked AI changes to protected file "${relative}". The file was not modified.`

        );

      } else {

        void vscode.window.showWarningMessage(

          `Protected file "${relative}" — unlock in CodeLock before editing. Changes were reverted.`

        );

      }

    }

  }



  private provenanceParams(uri: vscode.Uri): Record<string, string> {
    const p = resolveProvenance(uri);
    return {
      provenance_source: p.source,
      provenance_confidence: p.confidence,
      provenance_adapter: p.adapter,
    };
  }

  private async handleEngineDown(): Promise<void> {

    const action = await showEngineUnavailable();

    if (action === "retry") {

      await vscode.commands.executeCommand("codelock.retryEngine");

    }

    if (action === "logs") {

      await vscode.commands.executeCommand("codelock.viewLogs");

    }

  }



  private async revert(document: vscode.TextDocument): Promise<void> {

    const previous = this.originals.get(document.uri.toString());

    if (previous === undefined || previous === document.getText()) {

      return;

    }

    const edit = new vscode.WorkspaceEdit();

    const full = new vscode.Range(document.positionAt(0), document.positionAt(document.getText().length));

    edit.replace(document.uri, full, previous);

    await vscode.workspace.applyEdit(edit);

  }

}


