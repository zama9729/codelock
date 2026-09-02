import * as vscode from "vscode";

import { registerAgentEditDetection } from "./agentContext";

import { AgentBlockReporter } from "./agentReport";

import { ContextState } from "./contextState";

import { PolicyService } from "./policyService";

import { ChangeMonitor } from "./changeMonitor";

import { registerCommands } from "./commands";

import { EngineClient } from "./engineClient";

import { FileGuard } from "./fileGuard";

import { StatusBar } from "./statusBar";

import { ProtectionDecorations } from "./decorations";

import { ProtectionTreeProvider } from "./treeView";

import { SetupPanel } from "./ui/setupPanel";

import { ProjectStatus } from "./types";

import { lockAllWorkspaceSessions, lockSessionsOnIdeClose, lockSessionsOnStartup } from "./sessionLifecycle";

import { EncryptedContentProvider } from "./encryptedContent";

import { workspaceRoot } from "./workspace";



let setupPanel: SetupPanel | undefined;

let engineClient: EngineClient | undefined;

let fileGuard: FileGuard | undefined;



export async function activate(context: vscode.ExtensionContext): Promise<void> {

  const output = vscode.window.createOutputChannel("CodeLock");

  const reporter = new AgentBlockReporter(output);

  const engine = new EngineClient(output, context.extensionPath, context.extension.packageJSON.version);

  engineClient = engine;

  const tree = new ProtectionTreeProvider(engine);

  const statusBar = new StatusBar(engine);

  const decorations = new ProtectionDecorations(engine);

  const policies = new PolicyService(engine);

  const menuContext = new ContextState(engine, policies);

  let setup!: SetupPanel;

  const guard = new FileGuard(engine, output, reporter, () => {

    tree.refresh();

    decorations.refresh();

    void setup.refreshIfOpen();

    void menuContext.refresh();

  });

  fileGuard = guard;

  const encryptedContent = new EncryptedContentProvider(engine);

  setup = new SetupPanel(engine, context.extensionUri, policies, async () => {

    await statusBar.refresh();

    tree.refresh();

    decorations.refresh();

    guard.forgetAccess();

    await menuContext.refreshProject();

  });

  setupPanel = setup;



  context.subscriptions.push(

    output,

    engine,

    statusBar,

    setup,

    vscode.workspace.registerTextDocumentContentProvider("codelock", encryptedContent),

    vscode.window.registerTreeDataProvider("codelock.panel", tree),

    vscode.window.registerFileDecorationProvider(decorations)

  );



  guard.register(context);

  registerAgentEditDetection(context);

  const monitor = new ChangeMonitor(engine, output);

  monitor.start(context);

  registerCommands({ context, engine, tree, statusBar, guard, setup, output, policies, menuContext });



  void bootstrapEngine(engine, guard, setup, statusBar, tree, menuContext, output);

}



async function bootstrapEngine(

  engine: EngineClient,

  guard: FileGuard,

  setup: SetupPanel,

  statusBar: StatusBar,

  tree: ProtectionTreeProvider,

  menuContext: ContextState,

  output: vscode.OutputChannel

): Promise<void> {

  try {

    await engine.start();

    await lockSessionsOnStartup(engine);

    guard.forgetAccess();

    await statusBar.refresh();

    tree.refresh();

    await menuContext.refreshProject();

    const root = workspaceRoot();

    if (root) {

      const status = await engine.call<ProjectStatus>("status", { project_root: root });

      if (status.protected_count === 0) {

        void vscode.window

          .showInformationMessage("CodeLock is ready. Open it to lock files.", "Open CodeLock")

          .then((choice) => {

            if (choice === "Open CodeLock") {

              void setup.show();

            }

          });

      }

    }

  } catch (error) {

    const message = error instanceof Error ? error.message : "Engine failed to start";

    output.appendLine(message);

    void vscode.window

      .showErrorMessage(`CodeLock engine unavailable.\n\n${message}`, "Retry Setup", "View Logs")

      .then((choice) => {

        if (choice === "Retry Setup") {

          void vscode.commands.executeCommand("codelock.retryEngine");

        }

        if (choice === "View Logs") {

          output.show();

        }

      });

    void vscode.commands.executeCommand("workbench.view.extension.codelock");

  }

}



export async function deactivate(): Promise<void> {

  if (engineClient && lockSessionsOnIdeClose()) {

    await lockAllWorkspaceSessions(engineClient);

    fileGuard?.forgetAccess();

  }

  setupPanel?.dispose();

  engineClient?.dispose();

}


