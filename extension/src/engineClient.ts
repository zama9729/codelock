import { ChildProcessWithoutNullStreams, spawn } from "child_process";
import * as path from "path";
import * as vscode from "vscode";
import {
  clearDependencyMarker,
  ensureEngineRuntime,
  pythonModuleRoots,
  pythonPathFromConfig,
  resolvePython,
} from "./engineBootstrap";
import { EngineUnavailableError } from "./types";

interface Pending {
  resolve: (value: unknown) => void;
  reject: (error: Error) => void;
  timer: NodeJS.Timeout;
}

export class EngineClient {
  private process: ChildProcessWithoutNullStreams | undefined;
  private nextId = 1;
  private buffer = "";
  private readonly pending = new Map<number, Pending>();
  private starting: Promise<void> | undefined;
  private pythonParts: string[] | undefined;

  constructor(
    private readonly output: vscode.OutputChannel,
    private readonly extensionRoot: string,
    private readonly extensionVersion: string
  ) {}

  get available(): boolean {
    return Boolean(this.process && !this.process.killed);
  }

  async start(): Promise<void> {
    if (this.available) {
      return;
    }
    if (this.starting) {
      return this.starting;
    }
    this.starting = this.spawnEngine();
    try {
      await this.starting;
    } finally {
      this.starting = undefined;
    }
  }

  async call<T>(method: string, params: Record<string, unknown> = {}, timeoutMs = 20000): Promise<T> {
    await this.start();
    if (!this.process) {
      throw new EngineUnavailableError();
    }
    const id = this.nextId++;
    const payload = JSON.stringify({ jsonrpc: "2.0", id, method, params });
    return new Promise<T>((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new EngineUnavailableError("CodeLock engine timed out."));
      }, timeoutMs);
      this.pending.set(id, {
        resolve: (value) => resolve(value as T),
        reject,
        timer,
      });
      this.process?.stdin.write(payload + "\n");
    });
  }

  dispose(): void {
    for (const item of this.pending.values()) {
      clearTimeout(item.timer);
      item.reject(new EngineUnavailableError());
    }
    this.pending.clear();
    if (this.process) {
      this.process.kill();
      this.process = undefined;
    }
  }

  async reinstallRuntime(): Promise<void> {
    this.dispose();
    clearDependencyMarker(this.extensionRoot);
    this.pythonParts = undefined;
    await this.start();
  }

  private async spawnEngine(): Promise<void> {
    const configured = pythonPathFromConfig();
    this.pythonParts = await resolvePython(this.output, configured);
    await ensureEngineRuntime(this.extensionRoot, this.pythonParts, this.output, this.extensionVersion);
    const args = ["-m", "codelock.main", "--stdio"];
    const config = vscode.workspace.getConfiguration("codelock");
    if (config.get<boolean>("diagnosticMode")) {
      args.push("--diagnostic");
    }
    const pythonLabel = this.pythonParts.join(" ");
    this.output.appendLine(`Starting engine: ${pythonLabel} ${args.join(" ")}`);
    const child = spawn(this.pythonParts[0], [...this.pythonParts.slice(1), ...args], {
      cwd: this.extensionRoot,
      env: this.childEnv(),
      stdio: ["pipe", "pipe", "pipe"],
      windowsHide: true,
      shell: false,
    });
    this.process = child;
    child.stdout.setEncoding("utf8");
    child.stderr.setEncoding("utf8");
    child.stdout.on("data", (chunk: string) => this.onStdout(chunk));
    child.stderr.on("data", (chunk: string) => this.output.append(chunk));
    child.on("exit", (code) => {
      this.output.appendLine(`Engine exited with code ${code ?? "?"}`);
      this.process = undefined;
      for (const item of this.pending.values()) {
        clearTimeout(item.timer);
        item.reject(new EngineUnavailableError());
      }
      this.pending.clear();
    });
    child.on("error", (error) => {
      this.output.appendLine(`Engine spawn error: ${error.message}`);
      this.process = undefined;
    });
    await this.call("ping", {}, 8000);
  }

  private onStdout(chunk: string): void {
    this.buffer += chunk;
    if (this.buffer.length > 1_048_576) {
      this.buffer = "";
      this.output.appendLine("Engine output exceeded the maximum frame size.");
      return;
    }
    let newline = this.buffer.indexOf("\n");
    while (newline >= 0) {
      const line = this.buffer.slice(0, newline).trim();
      this.buffer = this.buffer.slice(newline + 1);
      if (line) {
        this.onMessage(line);
      }
      newline = this.buffer.indexOf("\n");
    }
  }

  private onMessage(line: string): void {
    let message: { id?: number; result?: unknown; error?: { message?: string } };
    try {
      message = JSON.parse(line) as { id?: number; result?: unknown; error?: { message?: string } };
    } catch {
      this.output.appendLine("Ignored malformed engine message.");
      return;
    }
    if (typeof message.id !== "number") {
      return;
    }
    const pending = this.pending.get(message.id);
    if (!pending) {
      return;
    }
    clearTimeout(pending.timer);
    this.pending.delete(message.id);
    if (message.error) {
      pending.reject(new Error(message.error.message || "Engine error"));
      return;
    }
    pending.resolve(message.result);
  }

  private childEnv(): NodeJS.ProcessEnv {
    const env = { ...process.env };
    const roots = pythonModuleRoots(this.extensionRoot);
    if (roots.length) {
      env.PYTHONPATH = env.PYTHONPATH
        ? `${roots.join(path.delimiter)}${path.delimiter}${env.PYTHONPATH}`
        : roots.join(path.delimiter);
    }
    return env;
  }
}
