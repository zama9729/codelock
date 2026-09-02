import { spawn } from "child_process";

import * as fs from "fs";

import * as path from "path";

import * as vscode from "vscode";



const DEP_MARKER = ".codelock-deps-ok";

const MIN_PYTHON: [number, number] = [3, 11];

const RUNTIME_PACKAGES = [

  "platformdirs>=4.2.0",

  "PyYAML>=6.0.1",

  "argon2-cffi>=23.1.0",

  "cryptography>=42.0.0",

  "click>=8.1.7",

];



interface PythonCandidate {

  parts: string[];

  version: [number, number];

}



export function pythonModuleRoots(extensionRoot: string): string[] {

  const bundled = path.join(extensionRoot, "python");

  const sitePackages = path.join(bundled, "site-packages");

  const repo = path.resolve(extensionRoot, "..", "core");

  return [sitePackages, bundled, repo].filter((dir) => {

    if (dir === sitePackages) {

      return fs.existsSync(sitePackages);

    }

    return fs.existsSync(path.join(dir, "codelock"));

  });

}



export function pythonPathFromConfig(): string | undefined {

  const configured = vscode.workspace.getConfiguration("codelock").get<string>("pythonPath");

  if (!configured?.trim()) {

    return undefined;

  }

  const value = configured.trim();

  if (/[;&|`$<>]/.test(value)) {

    throw new Error("codelock.pythonPath contains invalid characters.");

  }

  return value;

}



export async function resolvePython(

  output: vscode.OutputChannel,

  configured?: string

): Promise<string[]> {

  if (configured) {

    const candidate = await probePython([configured], output);

    if (candidate) {

      output.appendLine(`Using Python ${candidate.version[0]}.${candidate.version[1]} (${configured})`);

      return candidate.parts;

    }

    throw new Error(`Configured Python is missing or below 3.11: ${configured}`);

  }



  const candidates = await discoverPythonCandidates(output);

  const eligible = candidates.filter((item) => versionAtLeast(item.version, MIN_PYTHON));

  if (eligible.length) {

    const best = eligible.sort((a, b) => compareVersions(b.version, a.version))[0];

    output.appendLine(`Using Python ${best.version[0]}.${best.version[1]} (${best.parts.join(" ")})`);

    return best.parts;

  }



  const newest = candidates.sort((a, b) => compareVersions(b.version, a.version))[0];

  if (newest) {

    const found = `${newest.version[0]}.${newest.version[1]}`;

    const action = await vscode.window.showErrorMessage(

      `CodeLock needs Python 3.11 or newer. Found Python ${found} on this computer.`,

      "Install Python 3.12",

      "Set Python Path"

    );

    if (action === "Install Python 3.12") {

      void vscode.env.openExternal(vscode.Uri.parse("https://www.python.org/downloads/"));

    }

    if (action === "Set Python Path") {

      void vscode.commands.executeCommand("workbench.action.openSettings", "codelock.pythonPath");

    }

    throw new Error(`Python 3.11+ required (found ${found}). Install a newer Python or set codelock.pythonPath.`);

  }



  const action = await vscode.window.showErrorMessage(

    "CodeLock could not find Python 3.11+. Install Python and restart Cursor/VS Code.",

    "Install Python",

    "Set Python Path"

  );

  if (action === "Install Python") {

    void vscode.env.openExternal(vscode.Uri.parse("https://www.python.org/downloads/"));

  }

  if (action === "Set Python Path") {

    void vscode.commands.executeCommand("workbench.action.openSettings", "codelock.pythonPath");

  }

  throw new Error(

    "Python 3.11+ was not found. Install Python from python.org and restart, or set codelock.pythonPath."

  );

}



export async function ensureEngineRuntime(

  extensionRoot: string,

  pythonParts: string[],

  output: vscode.OutputChannel,

  extensionVersion: string

): Promise<void> {

  const sitePackages = path.join(extensionRoot, "python", "site-packages");

  const marker = path.join(sitePackages, DEP_MARKER);

  if (markerIsCurrent(marker, extensionVersion) && (await engineImportsOk(pythonParts, extensionRoot, output))) {

    return;

  }

  if (await engineImportsOk(pythonParts, extensionRoot, output)) {

    writeMarker(sitePackages, marker, extensionVersion);

    return;

  }

  await vscode.window.withProgress(

    {

      location: vscode.ProgressLocation.Notification,

      title: "CodeLock",

      cancellable: false,

    },

    async () => {

      output.appendLine("Setting up CodeLock Python engine (one-time setup)…");

      await upgradePip(pythonParts, extensionRoot, output);

      await installRuntimePackages(pythonParts, sitePackages, extensionRoot, output);

      if (!(await engineImportsOk(pythonParts, extensionRoot, output))) {

        throw new Error(

          "CodeLock could not load its Python engine after installing dependencies. See the CodeLock output log."

        );

      }

      writeMarker(sitePackages, marker, extensionVersion);

      output.appendLine("CodeLock Python engine ready.");

    }

  );

}



export function clearDependencyMarker(extensionRoot: string): void {

  const marker = path.join(extensionRoot, "python", "site-packages", DEP_MARKER);

  if (fs.existsSync(marker)) {

    fs.unlinkSync(marker);

  }

}



function markerIsCurrent(marker: string, extensionVersion: string): boolean {

  if (!fs.existsSync(marker)) {

    return false;

  }

  try {

    const raw = fs.readFileSync(marker, "utf8").trim();

    if (!raw.startsWith("{")) {

      return false;

    }

    const parsed = JSON.parse(raw) as { extensionVersion?: string };

    return parsed.extensionVersion === extensionVersion;

  } catch {

    return false;

  }

}



function writeMarker(sitePackages: string, marker: string, extensionVersion: string): void {

  fs.mkdirSync(sitePackages, { recursive: true });

  fs.writeFileSync(

    marker,

    JSON.stringify({ extensionVersion, installedAt: new Date().toISOString() }, null, 0),

    "utf8"

  );

}



async function discoverPythonCandidates(output: vscode.OutputChannel): Promise<PythonCandidate[]> {

  const seen = new Set<string>();

  const found: PythonCandidate[] = [];



  const add = async (parts: string[]) => {

    const key = parts.join("|");

    if (seen.has(key)) {

      return;

    }

    seen.add(key);

    const candidate = await probePython(parts, output);

    if (candidate) {

      found.push(candidate);

    }

  };



  if (process.platform === "win32") {

    const launcher = await listPyLauncherInstalls(output);

    for (const install of launcher) {

      await add(install.parts);

    }

    for (const minor of [14, 13, 12, 11]) {

      await add(["py", `-3.${minor}`]);

    }

    await add(["py", "-3"]);

  }



  await add(["python3"]);

  await add(["python"]);



  if (process.platform !== "win32") {

    for (const minor of [14, 13, 12, 11]) {

      await add([`python3.${minor}`]);

    }

  }



  return found;

}



async function listPyLauncherInstalls(output: vscode.OutputChannel): Promise<PythonCandidate[]> {

  const result = await runProcess(["py", "-0p"], [], "", output, 10000);

  if (result.code !== 0) {

    return [];

  }

  const installs: PythonCandidate[] = [];

  const lines = `${result.stdout}\n${result.stderr}`.split(/\r?\n/);

  for (const line of lines) {

    const match = line.match(/-V:3\.(\d+)\*?\s+(.+\.exe)\s*$/i);

    if (!match) {

      continue;

    }

    const minor = Number(match[1]);

    const exe = match[2].trim();

    if (!Number.isFinite(minor) || !exe) {

      continue;

    }

    installs.push({

      parts: [exe],

      version: [3, minor],

    });

  }

  return installs;

}



async function engineImportsOk(

  pythonParts: string[],

  extensionRoot: string,

  output: vscode.OutputChannel

): Promise<boolean> {

  const code = [

    "import platformdirs, yaml, argon2, cryptography, click",

    "import codelock.main",

    "print('ok')",

  ].join("; ");

  const result = await runProcess(pythonParts, ["-c", code], extensionRoot, output, 20000);

  return result.code === 0;

}



async function upgradePip(

  pythonParts: string[],

  extensionRoot: string,

  output: vscode.OutputChannel

): Promise<void> {

  output.appendLine("Upgrading pip (if available)…");

  await runProcess(

    pythonParts,

    ["-m", "pip", "install", "--disable-pip-version-check", "--upgrade", "pip"],

    extensionRoot,

    output,

    120000

  );

}



async function installRuntimePackages(

  pythonParts: string[],

  sitePackages: string,

  extensionRoot: string,

  output: vscode.OutputChannel

): Promise<void> {

  fs.mkdirSync(sitePackages, { recursive: true });

  const requirements = path.join(extensionRoot, "python", "requirements.txt");

  const pipArgs = [

    "-m",

    "pip",

    "install",

    "--disable-pip-version-check",

    "--no-warn-script-location",

    "--upgrade",

    "--target",

    sitePackages,

  ];

  if (fs.existsSync(requirements)) {

    pipArgs.push("-r", requirements);

  } else {

    pipArgs.push(...RUNTIME_PACKAGES);

  }

  let result = await runProcess(pythonParts, pipArgs, extensionRoot, output, 180000);

  if (result.code !== 0 && result.stderr.includes("No module named pip")) {

    output.appendLine("pip missing — bootstrapping pip…");

    await runProcess(pythonParts, ["-m", "ensurepip", "--upgrade"], extensionRoot, output, 120000);

    await upgradePip(pythonParts, extensionRoot, output);

    result = await runProcess(pythonParts, pipArgs, extensionRoot, output, 180000);

  }

  if (result.code !== 0) {

    output.appendLine(result.stderr || result.stdout);

    throw new Error(

      "Failed to install CodeLock Python packages. Ensure Python has internet access once, or run: python -m pip install platformdirs PyYAML argon2-cffi cryptography click"

    );

  }

}



async function probePython(parts: string[], output: vscode.OutputChannel): Promise<PythonCandidate | undefined> {

  const result = await runProcess(parts, ["-c", "import sys; print(sys.version_info[0], sys.version_info[1])"], "", output, 8000);

  if (result.code !== 0) {

    return undefined;

  }

  const match = result.stdout.match(/(\d+)\s+(\d+)/);

  if (!match) {

    return undefined;

  }

  const major = Number(match[1]);

  const minor = Number(match[2]);

  if (!Number.isFinite(major) || !Number.isFinite(minor)) {

    return undefined;

  }

  return { parts, version: [major, minor] };

}



function versionAtLeast(version: [number, number], minimum: [number, number]): boolean {

  return compareVersions(version, minimum) >= 0;

}



function compareVersions(a: [number, number], b: [number, number]): number {

  if (a[0] !== b[0]) {

    return a[0] - b[0];

  }

  return a[1] - b[1];

}



function runProcess(

  command: string[],

  args: string[],

  extensionRoot: string,

  output: vscode.OutputChannel,

  timeoutMs: number

): Promise<{ code: number | null; stdout: string; stderr: string }> {

  return new Promise((resolve, reject) => {

    const env = { ...process.env };

    if (extensionRoot) {

      const roots = pythonModuleRoots(extensionRoot);

      if (roots.length) {

        env.PYTHONPATH = env.PYTHONPATH

          ? `${roots.join(path.delimiter)}${path.delimiter}${env.PYTHONPATH}`

          : roots.join(path.delimiter);

      }

    }

    const child = spawn(command[0], [...command.slice(1), ...args], {

      env,

      windowsHide: true,

      shell: false,

    });

    let stdout = "";

    let stderr = "";

    const timer = setTimeout(() => {

      child.kill();

      reject(new Error(`Python command timed out: ${command.join(" ")} ${args.join(" ")}`));

    }, timeoutMs);

    child.stdout.on("data", (chunk: Buffer | string) => {

      stdout += String(chunk);

    });

    child.stderr.on("data", (chunk: Buffer | string) => {

      stderr += String(chunk);

      output.append(String(chunk));

    });

    child.on("error", () => {

      clearTimeout(timer);

      resolve({ code: 1, stdout, stderr });

    });

    child.on("close", (code) => {

      clearTimeout(timer);

      resolve({ code, stdout, stderr });

    });

  });

}

