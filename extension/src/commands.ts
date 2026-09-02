import * as vscode from "vscode";
import { showAudit } from "./auditView";
import { ContextState } from "./contextState";
import { showEngineUnavailable } from "./dialogs";
import { EngineClient } from "./engineClient";
import { FileGuard } from "./fileGuard";
import { PolicyService } from "./policyService";
import { StatusBar } from "./statusBar";
import { ProtectionTreeProvider } from "./treeView";
import { promptPassword } from "./ui/passwordPanel";
import { SetupPanel } from "./ui/setupPanel";
import { relativeToRoot, requireRoot } from "./workspace";
import { getDefaultUnlockDuration } from "./unlockDuration";

export function registerCommands(options: {
  context: vscode.ExtensionContext;
  engine: EngineClient;
  tree: ProtectionTreeProvider;
  statusBar: StatusBar;
  guard: FileGuard;
  setup: SetupPanel;
  output: vscode.OutputChannel;
  policies: PolicyService;
  menuContext: ContextState;
}): void {
  const { context, engine, tree, statusBar, guard, setup, output, policies, menuContext } = options;

  const refresh = async (uri?: vscode.Uri): Promise<void> => {
    await statusBar.refresh();
    tree.refresh();
    await guard.refreshReadonly();
    await menuContext.refresh(uri);
    await setup.refreshIfOpen();
  };

  const withEngine = async <T>(work: () => Promise<T>): Promise<T | undefined> => {
    try {
      return await work();
    } catch (error) {
      const message = error instanceof Error ? error.message : "CodeLock error";
      if (message.toLowerCase().includes("unavailable") || message.toLowerCase().includes("timed out")) {
        const action = await showEngineUnavailable();
        if (action === "retry") {
          await vscode.commands.executeCommand("codelock.retryEngine");
        }
        if (action === "logs") {
          output.show();
        }
        return undefined;
      }
      void vscode.window.showErrorMessage(message);
      output.appendLine(message);
      return undefined;
    }
  };

  const targets = (uri?: vscode.Uri, uris?: vscode.Uri[]): vscode.Uri[] => {
    if (uris?.length) {
      return uris;
    }
    if (uri) {
      return [uri];
    }
    const editor = vscode.window.activeTextEditor?.document.uri;
    return editor ? [editor] : [];
  };

  context.subscriptions.push(
    vscode.commands.registerCommand("codelock.protectResource", async (uri?: vscode.Uri, uris?: vscode.Uri[]) => {
      const list = targets(uri, uris);
      if (!list.length) {
        return;
      }
      await withEngine(async () => {
        const root = requireRoot(list[0]);
        const relativePaths = list.map((item) => relativeToRoot(root, item.fsPath));
        await setup.showProtectWizard(relativePaths);
        await refresh(list[0]);
      });
    }),
    vscode.commands.registerCommand("codelock.protectFolder", async (uri?: vscode.Uri) => {
      if (!uri) {
        return;
      }
      await withEngine(async () => {
        const root = requireRoot(uri);
        await setup.showProtectWizard([relativeToRoot(root, uri.fsPath)]);
        await refresh(uri);
      });
    }),
    vscode.commands.registerCommand("codelock.unlockFile", async (uri?: vscode.Uri) => {
      const target = uri ?? vscode.window.activeTextEditor?.document.uri;
      if (!target) {
        return;
      }
      await withEngine(async () => {
        const root = requireRoot(target);
        const relative = relativeToRoot(root, target.fsPath);
        const password = await promptPassword(
          relative,
          "Temporarily allow changes to this protected file."
        );
        if (!password) {
          return;
        }
        await engine.call("unlock", {
          project_root: root,
          path: target.fsPath,
          password,
          duration: getDefaultUnlockDuration(),
          source: "ide",
        });
        void vscode.window.showInformationMessage("File unlocked with your default authorization duration.");
        await refresh(target);
      });
    }),
    vscode.commands.registerCommand("codelock.lockAgain", async (uri?: vscode.Uri) => {
      const target = uri ?? vscode.window.activeTextEditor?.document.uri;
      if (!target) {
        return;
      }
      await withEngine(async () => {
        await engine.call("lock", { project_root: requireRoot(target), path: target.fsPath, source: "ide" });
        await refresh(target);
      });
    }),
    vscode.commands.registerCommand("codelock.removeProtection", async (uri?: vscode.Uri) => {
      const target = uri ?? vscode.window.activeTextEditor?.document.uri;
      if (!target) {
        return;
      }
      await withEngine(async () => {
        await policies.removeProtection(requireRoot(target), target);
        await refresh(target);
      });
    }),
    vscode.commands.registerCommand("codelock.changeProtection", async (uri?: vscode.Uri) => {
      const target = uri ?? vscode.window.activeTextEditor?.document.uri;
      if (!target) {
        return;
      }
      await withEngine(async () => {
        const root = requireRoot(target);
        await setup.showProtectWizard([relativeToRoot(root, target.fsPath)]);
        await refresh(target);
      });
    }),
    vscode.commands.registerCommand("codelock.managePolicies", async () => {
      await setup.show("policy");
    }),
    vscode.commands.registerCommand("codelock.openCodeLock", async () => {
      try {
        await vscode.commands.executeCommand("workbench.view.extension.codelock");
      } catch {
        // Older VS Code / Cursor builds may use a different command id.
      }
      await setup.show();
    }),
    vscode.commands.registerCommand("codelock.showPanel", async () => {
      await vscode.commands.executeCommand("codelock.openCodeLock");
    }),
    vscode.commands.registerCommand("codelock.openLocks", async () => {
      await setup.show("locks");
    }),
    vscode.commands.registerCommand("codelock.openPolicies", async () => {
      await setup.show("policy");
    }),
    vscode.commands.registerCommand("codelock.openCheck", async () => {
      await setup.show("settings");
    }),
    vscode.commands.registerCommand("codelock.openHistory", async () => {
      await setup.show("audit");
    }),
    vscode.commands.registerCommand("codelock.openSecurity", async () => {
      await setup.show("settings");
    }),
    vscode.commands.registerCommand("codelock.lockCodeLock", async () => {
      const root = requireRoot();
      await withEngine(async () => {
        await engine.call("lock_all", { project_root: root, source: "ide" });
        guard.forgetAccess();
        await refresh();
      });
      void vscode.window.showInformationMessage("CodeLock locked — authorization cleared.");
    }),
    // Legacy command aliases used by tests and older keybindings
    vscode.commands.registerCommand("codelock.protectFile", async (uri?: vscode.Uri) => {
      await vscode.commands.executeCommand("codelock.protectResource", uri);
    }),
    vscode.commands.registerCommand("codelock.unprotect", async (uri?: vscode.Uri) => {
      await vscode.commands.executeCommand("codelock.removeProtection", uri);
    }),
    vscode.commands.registerCommand("codelock.unlock", async (uri?: vscode.Uri) => {
      await vscode.commands.executeCommand("codelock.unlockFile", uri);
    }),
    vscode.commands.registerCommand("codelock.lock", async (uri?: vscode.Uri) => {
      await vscode.commands.executeCommand("codelock.lockAgain", uri);
    }),
    vscode.commands.registerCommand("codelock.setPassword", async (uri?: vscode.Uri) => {
      const password = await vscode.window.showInputBox({ title: "Set CodeLock password", password: true });
      if (!password) {
        return;
      }
      await withEngine(async () => {
        await engine.call("set_password", { project_root: requireRoot(uri), password, source: "ide" });
      });
    }),
    vscode.commands.registerCommand("codelock.reset", async (uri?: vscode.Uri) => {
      const password = await promptPassword("Remove all locks");
      if (!password) {
        return;
      }
      const confirm = await vscode.window.showWarningMessage(
        "Remove every CodeLock rule and password from this project?",
        { modal: true },
        "Remove all"
      );
      if (confirm !== "Remove all") {
        return;
      }
      await withEngine(async () => {
        await engine.call("reset", { project_root: requireRoot(uri), source: "ide", password });
        await refresh();
      });
    }),
    vscode.commands.registerCommand("codelock.showAudit", async (uri?: vscode.Uri) => {
      await withEngine(async () => {
        await showAudit(engine, uri);
      });
    }),
    vscode.commands.registerCommand("codelock.validatePolicy", async (uri?: vscode.Uri) => {
      await withEngine(async () => {
        const result = await engine.call<{ ok: boolean; issues: Array<{ level: string; message: string }> }>(
          "policy_validate",
          { project_root: requireRoot(uri) }
        );
        if (result.ok) {
          void vscode.window.showInformationMessage("CodeLock policy is valid.");
        } else {
          void vscode.window.showErrorMessage(result.issues[0]?.message ?? "Policy is invalid.");
        }
      });
    }),
    vscode.commands.registerCommand("codelock.retryEngine", async () => {
      try {
        await engine.reinstallRuntime();
        await refresh();
        void vscode.window.showInformationMessage("CodeLock engine is running.");
      } catch (error) {
        const message = error instanceof Error ? error.message : "CodeLock engine failed to start.";
        void vscode.window.showErrorMessage(message, "View Logs").then((choice) => {
          if (choice === "View Logs") {
            output.show();
          }
        });
      }
    }),
    vscode.commands.registerCommand("codelock.viewLogs", async () => {
      output.show();
    })
  );

  context.subscriptions.push(
    vscode.window.onDidChangeActiveTextEditor((editor) => {
      void menuContext.refresh(editor?.document.uri);
    })
  );
}
